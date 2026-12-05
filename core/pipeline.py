from __future__ import annotations

import os
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

from dotenv import load_dotenv

from agent import data_excerpt, execute_compute, generate_answer, propose_assumptions, replay_cached_compute
from checks import inspect_configured_conflicts, run_checks
from dedupe import remove_exact_duplicates, suggest_semantic_duplicates
from handover import write_handover
from knowledge_store import (
    data_fingerprint,
    learn_decisions,
    load_knowledge,
    match_verified_answer,
    read_verified_answers,
    redact_note,
    resolve_ambiguities,
    save_verified_answer,
)
from logger import log_step
from mission import build_mission, load_mission
from verify import verify_answer


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
STEPS = {
    1: "build_mission",
    2: "load_knowledge",
    3: "resolve_ambiguities",
    4: "check_data",
    5: "execute",
    6: "verify",
    7: "handover",
    8: "learn",
}


def _safe(value: Any) -> Any:
    if isinstance(value, str):
        return redact_note(value)
    if isinstance(value, dict):
        return {key: _safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_safe(item) for item in value]
    return value


def _step(
    state: dict[str, Any],
    number: int,
    input_data: Any,
    operation: Callable[[], Any],
    model: str | None = None,
) -> Any:
    started = time.perf_counter()
    callback = state.get("on_step")
    if callback:
        callback({"step": number, "name": STEPS[number], "status": "running", "model": model})
    try:
        output = operation()
        duration_ms = (time.perf_counter() - started) * 1000
        record = log_step(
            state["log_path"], number, STEPS[number], _safe(input_data), _safe(output),
            duration_ms, model,
        )
        state["progress"].append({"step": number, "name": STEPS[number], "status": "completed", "duration_ms": record["duration_ms"]})
        if callback:
            callback({**record, "status": "completed"})
        return output
    except Exception as exc:
        duration_ms = (time.perf_counter() - started) * 1000
        record = log_step(state["log_path"], number, STEPS[number], _safe(input_data), {"error": str(exc)}, duration_ms, model)
        state["progress"].append({"step": number, "name": STEPS[number], "status": "failed", "duration_ms": round(duration_ms, 2)})
        if callback:
            callback({**record, "status": "failed"})
        raise


def _usecase_dir(value: str | Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
        if not path.exists():
            path = (ROOT / value).resolve()
    if not path.is_dir():
        raise FileNotFoundError(f"Use-Case-Ordner nicht gefunden: {path}")
    return path


def _start_state(usecase_dir: Path, user_request: str, offline: bool, on_step: Callable[[dict[str, Any]], None] | None) -> dict[str, Any]:
    run_id = f"{datetime.now():%Y%m%d_%H%M%S_%f}_{re.sub(r'[^a-zA-Z0-9_-]+', '_', usecase_dir.name)}"
    run_dir = ROOT / "runs" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    return {
        "run_id": run_id,
        "run_dir": run_dir,
        "log_path": run_dir / "log.jsonl",
        "usecase_dir": usecase_dir,
        "user_request": user_request,
        "offline": offline,
        "on_step": on_step,
        "progress": [],
    }


def _data_paths(usecase_dir: Path, mission: dict[str, Any]) -> list[Path]:
    paths = [(usecase_dir / str(item)).resolve() for item in mission["data_files"]]
    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(f"Daten-Datei aus Mission fehlt: {path}")
        try:
            path.relative_to(ROOT)
        except ValueError as exc:
            raise ValueError("Daten-Dateien müssen innerhalb des Projektordners liegen.") from exc
    return paths


def _resolve_stage(state: dict[str, Any]) -> dict[str, Any]:
    cached = state["knowledge"].get("answer_match")
    cached_answers = {}
    if cached:
        cached_answers = {
            item["question"]: item["resolution"]
            for item in cached["entry"].get("resolutions", [])
            if item.get("status") in {"answered", "decision"}
        }
    resolved = resolve_ambiguities(state["mission"], state["knowledge"], {**cached_answers, **state["answers"]})
    assumptions: list[dict[str, str]] = []
    if resolved["questions"] and state["mission"].get("auto_assume"):
        if not state["offline"]:
            assumptions = propose_assumptions(state["mission"], resolved["questions"], state["knowledge"])
            resolved = resolve_ambiguities(state["mission"], state["knowledge"], state["answers"], assumptions)
    return {**resolved, "assumptions": assumptions}


def _advance_after_input(state: dict[str, Any], answers: dict[str, str] | None = None) -> dict[str, Any]:
    state["answers"] = answers or {}
    resolved = _step(
        state, 3,
        {"ambiguities": state["mission"].get("ambiguities", []), "answers": state["answers"], "auto_assume": state["mission"].get("auto_assume", False)},
        lambda: _resolve_stage(state),
        None if state["offline"] or not state["mission"].get("auto_assume") else os.getenv("MODEL"),
    )
    state["resolutions"] = resolved["resolved"]
    state["questions"] = resolved["questions"]
    state["assumptions"] = resolved["assumptions"]
    if state["questions"]:
        state["status"] = "needs_input"
        return state

    mission = state["mission"]
    paths = _data_paths(state["usecase_dir"], mission)

    def check_and_prepare() -> dict[str, Any]:
        flags = run_checks(paths, mission.get("joins", []), state["usecase_dir"], mission.get("conflict_checks", []))
        clean_paths = paths
        stats = []
        if mission.get("deduplicate_exact"):
            clean_paths, stats, dedupe_flags = remove_exact_duplicates(paths, state["run_dir"] / "deduplicated")
            flags = [flag for flag in flags if flag.get("type") != "duplicate_rows"] + dedupe_flags
        semantic_flags = suggest_semantic_duplicates(paths, offline=state["offline"]) if mission.get("semantic_dedupe") else []
        flags.extend(semantic_flags)
        return {"data_paths": clean_paths, "raw_data_paths": paths, "dedupe_stats": stats, "flags": flags, "semantic_candidates": semantic_flags}

    checked = _step(
        state, 4,
        {"files": [path.name for path in paths], "joins": mission.get("joins", []), "conflict_checks": mission.get("conflict_checks", [])},
        check_and_prepare,
        None if state["offline"] or not mission.get("semantic_dedupe") else os.getenv("MODEL"),
    )
    state.update(checked)
    state["status"] = "needs_confirmation"
    return state


def _apply_confirmed_duplicates(state: dict[str, Any], selections: dict[str, list[int]]) -> None:
    allowed: dict[str, set[int]] = {}
    for candidate in state.get("semantic_candidates", []):
        allowed.setdefault(candidate["file"], set()).update(candidate["row_ids"])
    confirmed = {
        file_name: sorted(set(row_ids).intersection(allowed.get(file_name, set())))
        for file_name, row_ids in selections.items()
    }
    confirmed = {file_name: row_ids for file_name, row_ids in confirmed.items() if row_ids}
    if not confirmed:
        return
    clean_paths, stats, flags = remove_exact_duplicates(
        state["raw_data_paths"], state["run_dir"] / "deduplicated_confirmed", confirmed,
    )
    state["data_paths"] = clean_paths
    state["dedupe_stats"] = stats
    state["flags"] = [
        flag for flag in state["flags"]
        if flag.get("type") not in {"duplicate_rows_removed", "semantic_duplicate_candidate"}
    ] + flags
    state["semantic_candidates"] = [
        candidate for candidate in state.get("semantic_candidates", [])
        if not set(candidate["row_ids"]).intersection(confirmed.get(candidate["file"], []))
    ]
    state["resolutions"].append({
        "question": "Remove user-confirmed semantic duplicate rows",
        "status": "answered",
        "resolution": str(confirmed),
        "reason": "User explicitly selected these AI-suggested row groups.",
    })
    log_step(
        state["log_path"], 4, STEPS[4], {"confirmed_duplicate_rows": confirmed},
        {"dedupe_stats": stats, "flags": flags}, 0, None,
    )


def _begin(
    usecase_dir: Path,
    user_request: str,
    offline: bool,
    on_step: Callable[[dict[str, Any]], None] | None,
) -> dict[str, Any]:
    state = _start_state(usecase_dir, user_request, offline, on_step)
    config = load_mission(usecase_dir / "mission.yaml")
    mission = _step(
        state, 1, {"user_request": user_request, "config": str(usecase_dir / "mission.yaml")},
        lambda: build_mission(usecase_dir, user_request, offline=offline),
        None if offline else os.getenv("MODEL"),
    )
    state["mission"] = mission
    data_paths = _data_paths(usecase_dir, mission)
    fingerprint = data_fingerprint(data_paths)
    def load_all_knowledge() -> dict[str, Any]:
        loaded = load_knowledge(usecase_dir)
        conflict_flags, conflict_questions = inspect_configured_conflicts(
            config.get("conflict_checks", []), usecase_dir, user_request,
        )
        loaded["conflict_flags"] = conflict_flags
        loaded["ambiguities"] = conflict_questions
        memory_namespace = mission.get("memory_namespace", usecase_dir.name)
        loaded["answer_match"] = match_verified_answer(
            user_request, fingerprint, memory_namespace, mission["task_type"],
            read_verified_answers(loaded["directory"]), offline=offline,
        )
        return loaded

    knowledge = _step(
        state, 2, {"global_rules": "core/rules.yaml", "usecase": usecase_dir.name, "knowledge": "knowledge/decisions.md"},
        load_all_knowledge,
        None if offline else os.getenv("MODEL"),
    )
    state["knowledge"] = knowledge
    state["data_paths"] = data_paths
    state["data_fingerprint"] = fingerprint
    state["memory_namespace"] = mission.get("memory_namespace", usecase_dir.name)
    answer_match = knowledge.get("answer_match")
    if answer_match and answer_match.get("mode") == "reuse":
        entry = answer_match["entry"]
        state["cache_notice"] = f"♻️ bereits verifiziert am {entry['verified_at']}"
    # Keep configuration available as an explicit input to the later generic stages.
    state["mission"].setdefault("task_type", config["task_type"])
    state["mission"]["ambiguities"] = list(dict.fromkeys(
        state["mission"].get("ambiguities", []) + knowledge.get("ambiguities", [])
    ))
    return _advance_after_input(state)


def _execute(state: dict[str, Any]) -> dict[str, Any]:
    mission = state["mission"]
    knowledge = state["knowledge"]
    task_type = mission["task_type"]
    cached = knowledge.get("answer_match")
    if cached and cached["mode"] == "reuse":
        entry = cached["entry"]
        operation = lambda: {
            "result": entry.get("result"),
            "evidence": entry.get("evidence", []),
            "compute_code": entry.get("compute_code"),
            "open_questions": [],
            "cache_reused": True,
            "verified_at": entry.get("verified_at"),
        }
    elif cached and cached["mode"] == "recompute":
        operation = lambda: replay_cached_compute(cached["entry"], state["data_paths"])
    elif task_type == "compute":
        operation = lambda: execute_compute(
            mission, knowledge["global_rules"], knowledge["usecase_rules"], knowledge,
            state["flags"], state["data_paths"], state["resolutions"], state.get("answers", {}),
            offline=state["offline"],
        )
    elif task_type in {"classify", "generate"}:
        operation = lambda: generate_answer(
            mission, knowledge["global_rules"], knowledge["usecase_rules"], knowledge["glossary"],
            knowledge, data_excerpt(state["data_paths"]), state["flags"], offline=state["offline"],
            approved_plan={"summary": mission.get("plan_summary"), "steps": mission.get("plan_steps", [])},
            clarifications=state.get("answers", {}), accepted_open_questions=state.get("questions", []),
        )
    else:
        raise ValueError(f"Unbekannter task_type in mission.yaml: {task_type}")
    return _step(
        state, 5,
        {
            "task_type": task_type,
            "mission": mission,
            "flags": state["flags"],
            "resolutions": state["resolutions"],
            "files": [path.name for path in state["data_paths"]],
        },
        operation,
        None if state["offline"] else os.getenv("MODEL"),
    )


def run(
    usecase_dir: str | Path,
    user_request: str,
    *,
    state: dict[str, Any] | None = None,
    answers: dict[str, str] | None = None,
    confirmed: bool = False,
    confirmed_duplicates: dict[str, list[int]] | None = None,
    offline: bool = False,
    on_step: Callable[[dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Run the shared eight-step pipeline, pausing for questions and approval as needed."""
    can_confirm = state is not None and state.get("status") == "needs_confirmation"
    if state is None:
        state = _begin(_usecase_dir(usecase_dir), user_request, offline, on_step)
    elif state.get("status") == "needs_input":
        state["on_step"] = on_step or state.get("on_step")
        state = _advance_after_input(state, answers)
    elif state.get("status") == "needs_confirmation":
        state["on_step"] = on_step or state.get("on_step")
    elif state.get("status") not in {"completed", "needs_input", "needs_confirmation"}:
        raise ValueError("Pipeline-Status kann nicht fortgesetzt werden.")

    if state.get("status") == "completed":
        return state
    if state.get("status") == "needs_input":
        return state
    if not can_confirm or not confirmed:
        state["status"] = "needs_confirmation"
        return state

    _apply_confirmed_duplicates(state, confirmed_duplicates or {})
    result = _execute(state)
    state["result"] = result
    verification = _step(
        state, 6, {"acceptance_criteria": state["mission"]["acceptance_criteria"], "result": result, "flags": state["flags"]},
        lambda: state["knowledge"]["answer_match"]["entry"]["verification"]
        if state["knowledge"].get("answer_match") and state["knowledge"]["answer_match"].get("mode") == "reuse"
        else verify_answer(result, state["mission"]["acceptance_criteria"], state["flags"], offline=state["offline"]),
        None if offline or (state["knowledge"].get("answer_match") and state["knowledge"]["answer_match"].get("mode") == "reuse") else os.getenv("MODEL"),
    )
    state["verification"] = verification
    path = _step(
        state, 7, {"result": result, "verification": verification, "flags": state["flags"]},
        lambda: write_handover(
            state["run_dir"], state["mission"], result, state["flags"], verification,
            state["resolutions"], result.get("open_questions", []), state.get("dedupe_stats", []),
            state["usecase_dir"],
        ),
    )
    state["handover_path"] = path
    learned = [item for item in state["resolutions"] if item.get("status") in {"answered", "assumption"}]
    def learn_and_cache() -> dict[str, Any]:
        learned_rows = learn_decisions(state["knowledge"]["directory"], state["run_id"], learned)
        handover_json = state["handover_path"].with_suffix(".json")
        handover = json.loads(handover_json.read_text(encoding="utf-8"))
        cached_answer = save_verified_answer(
            state["knowledge"]["directory"], state.get("memory_namespace", state["usecase_dir"].name),
            state["user_request"], state["mission"]["task_type"], state["data_fingerprint"],
            state["result"], state["verification"], state["resolutions"], handover["status"],
        )
        return {"decisions": learned_rows, "verified_answer_saved": bool(cached_answer)}

    learning = _step(
        state, 8, {"new_resolutions": learned},
        learn_and_cache,
    )
    state["learned"] = learning
    failed_checks = [
        item
        for group in (verification.get("criteria", []), verification.get("safety", []))
        for item in group
        if item.get("status") == "fail"
    ]
    state["quality_failures"] = failed_checks
    state["status"] = "quality_failed" if failed_checks else "completed"
    return state
