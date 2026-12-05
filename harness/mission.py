"""Problem 1: the mission. Draft from the config, gate, human confirmation, freeze with a hash.

One use case = one mission. It lists every task with its acceptance criterion and
deliverable, and every unclear point with its status:
  DECIDED D-xxx   a confirmed knowledge entry exists (never asked again)
  ASSUMPTION A-xx not blocking, the configured default is used and shown in the handover
  OPEN            a human must answer before the mission can be confirmed
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import yaml

from . import knowledge
from .core import (ROOT, Ctx, HarnessError, data_tables, finding, load_findings, now, read_json,
                   save_findings, write_json)

TEMPLATE = Path(__file__).parent / "templates" / "mission.md"
REQUIRED_SECTIONS = ["Goal", "Scope", "Out of scope", "Inputs", "Acceptance criteria", "Deliverables"]
RUN_FILES = re.compile(r"^(mission\.(md|json)|findings\.json|evidence\.jsonl|trace\.jsonl|result.*\.json|"
                       r"handover\.(md|json)|cost\.json|agent\.(log|pid))$")


# ---------------------------------------------------------------- questions (unclear points)

def _affects(ctx: Ctx, point: dict) -> list[str]:
    """Items a decision point affects: listed in the config or matched in the item text."""
    if point.get("affects"):
        return [str(a) for a in point["affects"]]
    if not point.get("match"):
        return []
    pattern = re.compile(point["match"], re.IGNORECASE)
    return [i["id"] for task in (ctx.config.get("tasks") or {}) for i in ctx.items(task) if pattern.search(i["text"])]


def build_questions(ctx: Ctx, findings: list[dict]) -> list[dict]:
    """Unclear points from the config (decision_points) and from findings that carry a
    knowledge_key, each resolved against knowledge/decisions.md."""
    questions: dict[str, dict] = {}
    for p in ctx.config.get("decision_points") or []:
        questions[p["key"]] = {"key": p["key"], "question": p["question"], "options": p.get("options", []),
                               "affects": _affects(ctx, p), "blocking": p.get("blocking", True),
                               "default": p.get("default")}
    for f in findings:
        key = f.get("knowledge_key")
        if not key or f["type"] in ("known_decision", "proposal_unconfirmed"):
            continue
        if key in questions:
            questions[key].setdefault("findings", []).append(f["id"])
            if not questions[key]["options"]:
                questions[key]["options"] = f.get("options", [])
        else:
            questions[key] = {"key": key, "question": f"{f['what']} Which one applies?",
                              "options": f.get("options", []), "affects": [], "blocking": True,
                              "default": None, "findings": [f["id"]]}
    n = 0
    for q in questions.values():
        entry, proposal = knowledge.lookup(q["key"]), knowledge.lookup(q["key"], "proposed")
        if entry:
            q.update(status="decided", decision=entry["id"], answer=entry.get("answer", ""))
        elif not q["blocking"] and q.get("default"):
            n += 1
            q.update(status="assumption", assumption_id=f"A-{n:02d}", answer=q["default"])
        else:
            q["status"] = "open"
            if proposal:
                q["proposal"] = f"{proposal['id']}: {proposal.get('answer', '')}"
    return list(questions.values())


def refresh_finding_status(run_dir: Path, questions: list[dict]) -> None:
    by_key = {q["key"]: q for q in questions}
    findings = load_findings(run_dir)
    for f in findings:
        q = by_key.get(f.get("knowledge_key"))
        if not q or f["type"] in ("known_decision", "proposal_unconfirmed"):
            continue
        if q["status"] == "decided":
            f.update(status="resolved_by_knowledge", decision=q["decision"])
        elif q["status"] == "assumption":
            f.update(status="assumption", assumption=q["assumption_id"])
        else:
            f["status"] = "asked_user"
    save_findings(run_dir, findings)


# ---------------------------------------------------------------- render and parse

def _question_line(q: dict) -> str:
    parts = [f"[{q['key']}] {q['question']}"]
    if q.get("options"):
        parts.append("options: " + " / ".join(map(str, q["options"])))
    if q.get("affects"):
        parts.append("affects: " + ", ".join(q["affects"]))
    if q["status"] == "decided":
        parts.append(f"DECIDED {q['decision']}: {q['answer']}")
    elif q["status"] == "assumption":
        parts.append(f"ASSUMPTION {q['assumption_id']}: {q['answer']}")
    else:
        parts.append("OPEN" + (f" (proposal awaiting confirmation: {q['proposal']})" if q.get("proposal") else ""))
    return "- " + " | ".join(parts)


def _bullets(lines: list[str]) -> str:
    return "\n".join(f"- {line}" for line in lines) if lines else "- none"


def _sections(ctx: Ctx, tasks: list[dict], questions: list[dict]) -> dict:
    cfg = ctx.config
    counts = {t: ctx.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in data_tables(ctx.db)}
    decisions = knowledge.in_scope(ctx.usecase)
    learnings = knowledge.in_scope(ctx.usecase, kind="learnings")
    return {
        "title": cfg.get("title", ctx.usecase),
        "goal": cfg.get("goal", "").strip(),
        "scope": _bullets(cfg.get("scope", [])),
        "out_of_scope": _bullets(cfg.get("out_of_scope", [])),
        "inputs": _bullets([f"{t} ({n} rows)" for t, n in counts.items()]),
        "criteria": _bullets([f"{t['id']}: {t['task']} Accepted when: {t['acceptance']}" for t in tasks]),
        "deliverables": _bullets([f"{t['id']}: {t['deliverable']}" for t in tasks]),
        "questions": "\n".join(_question_line(q) for q in questions) or "- none",
        "decisions": _bullets([f"{e['id']} {e['key']}: {e.get('answer', '')} (decided by {e.get('decided_by', '?')}, {e.get('date', '?')})"
                               for e in decisions]),
        "hints": _bullets([f"{e['id']} {e['key']}: {e.get('answer', '')}" for e in learnings]),
    }


def _tasks(ctx: Ctx) -> list[dict]:
    """Tasks and acceptance criteria come from the data set's own task table."""
    cfg_tasks = ctx.config.get("tasks") or {}
    rows = ctx.query(f"SELECT task_id, task, acceptance_criteria FROM {ctx.config['tasks_table']} ORDER BY 1")
    tasks = []
    for r in rows:
        if r["task_id"] not in cfg_tasks:
            continue
        tcfg = cfg_tasks[r["task_id"]] or {}
        n = len(ctx.items(r["task_id"]))
        tasks.append({"id": r["task_id"], "task": r["task"], "acceptance": r["acceptance_criteria"],
                      "deliverable": tcfg.get("deliverable", "one result item") + f" ({n} item(s) in result.json)",
                      "items": n})
    return tasks


def parse(run_dir: Path) -> tuple[dict, dict, str]:
    """Returns (front matter, sections by title, full text)."""
    path = run_dir / "mission.md"
    if not path.exists():
        raise HarnessError(f"{run_dir.name} has no mission.md. Run: python3 harness.py mission draft <usecase>")
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.DOTALL)
    if not m:
        raise HarnessError("mission.md has no YAML front matter.")
    front = yaml.safe_load(m.group(1)) or {}
    sections = {}
    for part in re.split(r"^## ", m.group(2), flags=re.MULTILINE)[1:]:
        title, _, body = part.partition("\n")
        sections[title.strip()] = body.strip()
    return front, sections, text


def _hash(text: str) -> str:
    return hashlib.sha256(re.sub(r"^hash:.*$", "hash:", text, count=1, flags=re.MULTILINE).encode("utf-8")).hexdigest()


def _set_front(text: str, **fields) -> str:
    for key, value in fields.items():
        text = re.sub(rf"^{key}:.*$", f"{key}: {value}".rstrip(), text, count=1, flags=re.MULTILINE)
    return text


def _set_section(text: str, title: str, body: str) -> str:
    return re.sub(rf"(^## {re.escape(title)}\n).*?(?=^## |\Z)", lambda m: m.group(1) + body + "\n\n",
                  text, count=1, flags=re.MULTILINE | re.DOTALL)


# ---------------------------------------------------------------- draft, gate, confirm, verify

def draft(ctx: Ctx, findings: list[dict]) -> list[dict]:
    tasks = _tasks(ctx)
    questions = build_questions(ctx, findings)
    s = _sections(ctx, tasks, questions)
    text = TEMPLATE.read_text(encoding="utf-8").format(
        usecase=ctx.usecase, run=ctx.run_dir.name, tasks=", ".join(t["id"] for t in tasks), **s)
    (ctx.run_dir / "mission.md").write_text(text, encoding="utf-8")
    write_json(ctx.run_dir / "mission.json", {
        "usecase": ctx.usecase, "run": ctx.run_dir.name, "title": s["title"], "goal": s["goal"],
        "status": "draft", "confirmed_by": None, "confirmed_at": None, "hash": None, "created_at": now(),
        "tasks": tasks, "questions": questions})
    refresh_finding_status(ctx.run_dir, questions)
    return questions


def gate(run_dir: Path) -> list[str]:
    """Deterministic gate. Returns the concrete problems; empty means the mission may be confirmed."""
    front, sections, text = parse(run_dir)
    problems = [f"front matter: '{f}' is empty" for f in ("usecase", "run", "tasks", "status") if not front.get(f)]
    for title in REQUIRED_SECTIONS:
        if not sections.get(title) or sections[title] == "- none":
            problems.append(f"section '{title}' is empty")
    body = text.split("---", 2)[-1]
    for placeholder in sorted(set(re.findall(r"<[^<>\n]{2,60}>|\bTODO\b|\bTBD\b", body))):
        problems.append(f"placeholder left in the mission: {placeholder}")
    criteria = sections.get("Acceptance criteria", "")
    for line in criteria.splitlines():
        if line.strip() and not re.match(r"^- [\w.-]+: \S", line):
            problems.append(f"acceptance criterion without an ID: {line.strip()[:60]}")
    crit_ids = set(re.findall(r"^- ([\w.-]+): ", criteria, re.MULTILINE))
    deliv_ids = set(re.findall(r"^- ([\w.-]+): ", sections.get("Deliverables", ""), re.MULTILINE))
    for task in front.get("tasks") or []:
        if task not in crit_ids:
            problems.append(f"task {task} has no acceptance criterion")
        if task not in deliv_ids:
            problems.append(f"task {task} has no deliverable")
    return problems


def confirm(ctx: Ctx, by: str) -> list[dict]:
    """Human confirmation. Refuses while the gate fails or a question is open, then freezes."""
    problems = gate(ctx.run_dir)
    if problems:
        raise HarnessError("Mission fails the gate, nothing runs:\n" + "\n".join(f"  - {p}" for p in problems))
    questions = build_questions(ctx, [f for f in load_findings(ctx.run_dir) if f.get("phase") == "profile"])
    still_open = [q for q in questions if q["status"] == "open"]
    if still_open:
        lines = [f"  - [{q['key']}] {q['question']}" + (f"\n      options: {' / '.join(map(str, q['options']))}" if q["options"] else "")
                 for q in still_open]
        raise HarnessError(
            f"{len(still_open)} question(s) are still open. Ask the human, then store each answer with\n"
            "  python3 harness.py knowledge add --key <key> --answer \"...\" --reason \"...\" --source \"...\" --decided-by <name>\n"
            + "\n".join(lines))
    _, _, text = parse(ctx.run_dir)
    s = _sections(ctx, _tasks(ctx), questions)
    text = _set_section(text, "Open questions", s["questions"])
    text = _set_section(text, "Known decisions", s["decisions"])
    stamp = now()
    text = _set_front(text, status="confirmed", confirmed_by=by, confirmed_at=stamp, hash="")
    text = _set_front(text, hash=_hash(text))
    (ctx.run_dir / "mission.md").write_text(text, encoding="utf-8")
    meta = read_json(ctx.run_dir / "mission.json")
    meta.update(status="confirmed", confirmed_by=by, confirmed_at=stamp, hash=_hash(text), questions=questions)
    write_json(ctx.run_dir / "mission.json", meta)
    refresh_finding_status(ctx.run_dir, questions)
    return questions


def verify(run_dir: Path) -> dict:
    """The run is bound to the confirmed mission. Raises if it is unconfirmed or was changed."""
    front, _, text = parse(run_dir)
    if front.get("status") != "confirmed":
        raise HarnessError("The mission is not confirmed. Show the human the mission and the open questions; "
                           "work starts only after: python3 harness.py mission confirm --by <name>")
    if front.get("hash") != _hash(text):
        raise HarnessError("mission.md was changed after confirmation (hash mismatch). A changed request needs a new mission.")
    return front


# ---------------------------------------------------------------- module contract

def profile(ctx: Ctx) -> list[dict]:
    """Ambiguous terms in the task text (config: decision_points)."""
    out = []
    for p in ctx.config.get("decision_points") or []:
        affects = _affects(ctx, p)
        out.append(finding(1, "ambiguity", "high" if p.get("blocking", True) else "medium",
                           f"task text: '{p.get('term', p['key'])}'" + (f" in {', '.join(affects)}" if affects else ""),
                           p["question"], knowledge_key=p["key"], options=p.get("options"), affects=affects))
    return out


def check(ctx: Ctx) -> list[dict]:
    out = []
    try:
        verify(ctx.run_dir)
    except HarnessError as exc:
        out.append(finding(1, "mission_invalid", "high", "mission.md", str(exc), phase="check", run_level=True))
    for path in sorted(ctx.run_dir.iterdir()):
        if not RUN_FILES.match(path.name):
            out.append(finding(1, "out_of_scope", "low", f"runs/{ctx.run_dir.name}/{path.name}",
                               "File is not a deliverable of the mission.", phase="check"))
    return out
