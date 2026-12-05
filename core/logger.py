from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def log_event(path: Path, event: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "details": details or {},
    }
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    return record


def log_step(
    path: Path,
    step: int,
    name: str,
    input_data: Any,
    output_data: Any,
    duration_ms: float,
    model: str | None = None,
) -> dict[str, Any]:
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "step": step,
        "name": name,
        "input": input_data,
        "input_summary": input_data,
        "output": output_data,
        "duration_ms": round(duration_ms, 2),
        "model": model,
    }
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
    return record