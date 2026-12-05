from __future__ import annotations

import hashlib
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)")
PERSON_RE = re.compile(
    r"\b((?:customer|contact|name|Mr\.?|Mrs\.?|Ms\.?|Herr|Frau)\s*[:=]?\s*)"
    r"[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?(?:\s+[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?)?",
    re.IGNORECASE,
)
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:[\s-]?[A-Z0-9]){11,30}\b", re.I)


def _read_yaml(path: Path) -> Any:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def load_knowledge(usecase_dir: Path) -> dict[str, Any]:
    knowledge_dir = ROOT / "knowledge"
    return {
        "global_rules": _read_yaml(ROOT / "core" / "rules.yaml"),
        "usecase_rules": _read_yaml(usecase_dir / "rules.yaml"),
        "glossary": _read_yaml(usecase_dir / "glossary.yaml"),
        "decisions": (knowledge_dir / "decisions.md").read_text(encoding="utf-8"),
        "traps": (knowledge_dir / "traps.md").read_text(encoding="utf-8"),
        "directory": knowledge_dir,
    }


def data_fingerprint(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: item.name):
        digest.update(path.name.encode("utf-8"))
        with path.open("rb") as file:
            for block in iter(lambda: file.read(1024 * 1024), b""):
                digest.update(block)
    return digest.hexdigest()


def _contains_pii(value: Any) -> bool:
    text = json.dumps(value, ensure_ascii=False, default=str)
    return bool(EMAIL_RE.search(text) or PHONE_RE.search(text) or PERSON_RE.search(text) or IBAN_RE.search(text))


def read_verified_answers(knowledge_dir: Path) -> list[dict[str, Any]]:
    path = knowledge_dir / "answers.json"
    if not path.exists():
        return []
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [item for item in value.get("answers", []) if isinstance(item, dict) and item.get("status") == "green"]


def match_verified_answer(
    question: str,
    fingerprint: str,
    usecase: str,
    task_type: str,
    entries: list[dict[str, Any]],
    offline: bool = False,
) -> dict[str, Any] | None:
    candidates = [
        item for item in entries
        if item.get("status") == "green" and item.get("usecase") == usecase
        and item.get("task_type") == task_type
        and (task_type != "compute" or item.get("compute_code"))
    ]
    if not candidates:
        return None
    selected = None
    if offline:
        selected = next((item for item in candidates if item.get("question", "").casefold() == question.casefold()), None)
    else:
        from agent import _client

        choices = [{"id": item["id"], "question": redact_note(str(item["question"]))} for item in candidates]
        prompt = {
            "new_question": redact_note(question),
            "verified_questions": choices,
            "instruction": "Select the ID only if it is semantically the same analytical question. Otherwise return null.",
            "schema": {"match_id": "id or null"},
        }
        response = _client().chat.completions.create(
            model=os.environ["MODEL"],
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "Compare question meaning only. Do not solve either question. Return JSON only."},
                {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)},
            ],
        )
        match_id = json.loads(response.choices[0].message.content or "{}").get("match_id")
        selected = next((item for item in candidates if item.get("id") == match_id), None)
    if not selected:
        return None
    if selected.get("data_fingerprint") == fingerprint:
        return {"mode": "reuse", "entry": selected}
    if task_type == "compute":
        return {"mode": "recompute", "entry": selected}
    return None


def save_verified_answer(
    knowledge_dir: Path,
    usecase: str,
    question: str,
    task_type: str,
    fingerprint: str,
    result: dict[str, Any],
    verification: dict[str, Any],
    resolutions: list[dict[str, str]],
    handover_status: str,
) -> dict[str, Any] | None:
    if handover_status != "green" or _contains_pii({"question": question, "result": result}):
        return None
    checks = verification.get("criteria", []) + verification.get("safety", [])
    if not checks or any(item.get("status") != "pass" for item in checks):
        return None
    identifier = hashlib.sha256(f"{usecase}\0{question}\0{fingerprint}".encode("utf-8")).hexdigest()[:20]
    entry = {
        "id": identifier,
        "usecase": usecase,
        "question": question,
        "task_type": task_type,
        "data_fingerprint": fingerprint,
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "status": "green",
        "result": result.get("result"),
        "evidence": result.get("evidence", []),
        "compute_code": result.get("compute_code"),
        "resolutions": resolutions,
        "verification": verification,
    }
    path = knowledge_dir / "answers.json"
    try:
        cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"answers": []}
    except json.JSONDecodeError:
        cache = {"answers": []}
    entries = [item for item in cache.get("answers", []) if item.get("id") != identifier]
    entries.append(entry)
    path.write_text(json.dumps({"answers": entries}, ensure_ascii=False, indent=2), encoding="utf-8")
    return entry


def _known_decisions(text: str) -> dict[str, str]:
    decisions: dict[str, str] = {}
    question = None
    for line in text.splitlines():
        if line.startswith("Question: "):
            question = line.removeprefix("Question: ").strip()
        elif question and line.startswith("Decision: "):
            decisions[question.casefold()] = line.removeprefix("Decision: ").strip()
            question = None
    return decisions


def resolve_ambiguities(
    mission: dict[str, Any],
    knowledge: dict[str, Any],
    answers: dict[str, str] | None = None,
    assumptions: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    answers = answers or {}
    assumptions_by_question = {item["question"]: item for item in assumptions or []}
    decisions = _known_decisions(str(knowledge.get("decisions", "")))
    resolved = []
    questions = []
    for ambiguity in mission.get("ambiguities", []):
        question = str(ambiguity)
        if answers.get(question, "").strip():
            resolved.append({"question": question, "status": "answered", "resolution": answers[question].strip()})
        elif question.casefold() in decisions:
            resolved.append({"question": question, "status": "decision", "resolution": decisions[question.casefold()]})
        elif question in assumptions_by_question:
            item = assumptions_by_question[question]
            resolved.append({
                "question": question,
                "status": "assumption",
                "resolution": item["assumption"],
                "reason": item.get("reason", ""),
            })
        else:
            questions.append(question)
    return {"resolved": resolved, "questions": questions, "status": "needs_input" if questions else "resolved"}


def redact_note(value: str) -> str:
    value = EMAIL_RE.sub("[redacted email]", value)
    value = PHONE_RE.sub("[redacted phone]", value)
    return PERSON_RE.sub(r"\1[redacted name]", value)


def learn_decisions(
    knowledge_dir: Path,
    run_id: str,
    resolutions: list[dict[str, str]],
) -> list[str]:
    if not resolutions:
        return []
    lines = [f"\n## {run_id}\n"]
    for item in resolutions:
        question = redact_note(str(item["question"]))
        resolution = redact_note(str(item["resolution"]))
        status = item.get("status", "answered")
        lines.extend([
            f"Question: {question}\n",
            f"Decision: {resolution}\n",
            f"Type: {status}\n",
        ])
    with (knowledge_dir / "decisions.md").open("a", encoding="utf-8") as file:
        file.writelines(lines)
    return lines
