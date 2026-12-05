from pathlib import Path
from typing import Any
import json
import os
import re

import yaml


REQUIRED_FIELDS = (
    "goal",
    "scope",
    "data_files",
    "acceptance_criteria",
    "open_questions",
    "output_format",
    "task_type",
)


def _matching_hints(config: dict[str, Any], user_request: str) -> list[str]:
    hints = []
    request = user_request.casefold()
    for hint in config.get("ambiguity_hints", []):
        if isinstance(hint, str):
            hints.append(hint)
        elif isinstance(hint, dict):
            triggers = [str(item).casefold() for item in hint.get("when", [])]
            if not triggers or any(trigger in request for trigger in triggers):
                hints.append(str(hint.get("text", "")))
    return [hint for hint in hints if hint]


def _offline_task_type(user_request: str) -> str:
    text = user_request.casefold()
    if re.search(r"\b(classify|klassifizi\w*|kategorie|label)\b", text):
        return "classify"
    if re.search(r"\b(how many|how much|sum|total|count|average|revenue|umsatz|wie viele|wie viel|summe|anzahl|durchschnitt)\b", text):
        return "compute"
    return "generate"


def load_mission(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as file:
        mission = yaml.safe_load(file) or {}
    if not isinstance(mission, dict):
        raise ValueError("mission.yaml muss ein YAML-Objekt enthalten.")
    missing = missing_fields(mission)
    if missing:
        raise ValueError("Fehlende Pflichtfelder in mission.yaml: " + ", ".join(missing))
    return mission


def missing_fields(mission: dict[str, Any]) -> list[str]:
    return [
        field
        for field in REQUIRED_FIELDS
        if field not in mission or mission[field] is None or mission[field] == ""
    ]


def build_mission(usecase_dir: Path, user_request: str, offline: bool = False) -> dict[str, Any]:
    config = load_mission(usecase_dir / "mission.yaml")
    if offline:
        mission = dict(config)
        mission["goal"] = user_request or str(config["goal"])
        mission["user_request"] = user_request
        if config.get("task_type") == "auto":
            mission["task_type"] = _offline_task_type(user_request)
        mission["ambiguities"] = _matching_hints(config, user_request)
        mission["plan_summary"] = f"{mission['goal']}"
        mission["plan_steps"] = [
            "Mission und Datenregeln prüfen.",
            "Konfigurierte Datenquellen und Qualitätsflags untersuchen.",
            "Ergebnis reproduzierbar ausführen und Kriterien prüfen.",
        ]
        return mission

    from agent import _client

    prompt = {
        "user_request": user_request,
        "usecase_mission_config": config,
        "required_json_fields": [
            "goal", "scope", "data_files", "acceptance_criteria", "ambiguities", "task_type",
            "plan_summary", "plan_steps",
        ],
        "rules": [
            "Use only data_files already listed in the configuration.",
            "Keep task_type from the configuration unless it is 'auto'; then infer compute, classify, or generate from the request.",
            "List each missing or conflicting requirement in ambiguities; do not silently assume.",
            "Give a short plan_summary and 2-5 plan_steps, without answering or calculating the task.",
            "Keep the user's exact question within the scope of the config.",
        ],
    }
    response = _client().chat.completions.create(
        model=os.environ["MODEL"],
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "Convert the request into a structured mission. Return JSON only; do not answer the request."},
            {"role": "user", "content": json.dumps(prompt, ensure_ascii=False, default=str)},
        ],
    )
    generated = json.loads(response.choices[0].message.content or "{}")
    if not isinstance(generated, dict):
        raise ValueError("build_mission muss ein JSON-Objekt liefern.")
    allowed_files = set(config["data_files"])
    requested_files = generated.get("data_files", list(config["data_files"]))
    if not isinstance(requested_files, list) or not set(requested_files).issubset(allowed_files):
        raise ValueError("Die generierte Mission referenziert nicht konfigurierte data_files.")
    mission = dict(config)
    for field in ("goal", "scope", "acceptance_criteria"):
        if field in generated:
            mission[field] = generated[field]
    mission["data_files"] = requested_files
    if config.get("task_type") == "auto":
        task_type = generated.get("task_type", "generate")
        if task_type not in {"compute", "classify", "generate"}:
            raise ValueError("task_type muss compute, classify oder generate sein.")
        mission["task_type"] = task_type
    generated_ambiguities = generated.get("ambiguities", [])
    if isinstance(generated_ambiguities, str):
        generated_ambiguities = [generated_ambiguities]
    mission["ambiguities"] = list(dict.fromkeys(
        [str(item) for item in generated_ambiguities] + _matching_hints(config, user_request)
    ))
    mission["user_request"] = user_request
    mission["plan_summary"] = str(generated.get("plan_summary", mission["goal"]))
    mission["plan_steps"] = [str(item) for item in generated.get("plan_steps", [])]
    missing = missing_fields(mission)
    if missing:
        raise ValueError("build_mission lieferte eine unvollständige Mission: " + ", ".join(missing))
    return mission