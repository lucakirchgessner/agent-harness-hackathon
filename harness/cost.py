"""Problem 5: cost, tools and prompts grow with every use case.

The harness keeps them flat: one core for every use case (footprint finding), a hard
query budget per run (enforced in `sql`), and the real model cost in the handover
(taken from the OpenCode session export, see record()).
"""
from __future__ import annotations

import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from .core import ROOT, Ctx, finding, read_json, read_jsonl, write_json

DEFAULT_LIMITS = {"max_sql_calls": 200, "max_rows": 200, "budget_usd": 5.0}


def limits(config: dict) -> dict:
    return {**DEFAULT_LIMITS, **(config.get("limits") or {})}


def summary(run_dir: Path) -> dict:
    """Cost of a run: harness-side counters from the trace plus model cost if recorded."""
    trace = read_jsonl(run_dir / "trace.jsonl")
    evidence = read_jsonl(run_dir / "evidence.jsonl")
    out = {"commands": len(trace), "sql_calls": len(evidence), "rows_returned": sum(e.get("rows", 0) for e in evidence),
           "duration_s": None, "model": None, "cost_usd": None, "tokens": None, "source": "not recorded"}
    if len(trace) > 1:
        first, last = (datetime.fromisoformat(t["ts"]) for t in (trace[0], trace[-1]))
        out["duration_s"] = int((last - first).total_seconds())
    out.update(read_json(run_dir / "cost.json", {}) or {})
    return out


def parse_export(data: dict) -> dict:
    """Model, tokens and cost from an OpenCode session export (`opencode session export <id>`)."""
    info = data.get("info") or {}
    tokens = info.get("tokens") or {}
    cache = tokens.get("cache") or {}
    model = next((m["model"].get("id") for m in data.get("messages", [])
                  if isinstance(m.get("model"), dict) and m["model"].get("id")), None)
    return {"session": info.get("id"), "model": model, "cost_usd": round(float(info.get("cost") or 0), 4),
            "tokens": {"input": tokens.get("input", 0), "output": tokens.get("output", 0),
                       "reasoning": tokens.get("reasoning", 0), "cache_read": cache.get("read", 0),
                       "cache_write": cache.get("write", 0)},
            "source": "opencode session export"}


def record(run_dir: Path, export_path: Path) -> dict:
    total = parse_export(json.loads(export_path.read_text(encoding="utf-8")))
    write_json(run_dir / "cost.json", total)
    return total


def note_session(run_dir: Path, session: str) -> None:
    """The guard plugin passes the OpenCode session ID; remember it for the cost lookup."""
    current = read_json(run_dir / "cost.json", {}) or {}
    if current.get("session") != session:
        write_json(run_dir / "cost.json", {**current, "session": session})


def refresh(run_dir: Path) -> None:
    """Ask OpenCode for the session's cost so far. Best effort: without OpenCode the cost stays as it is."""
    session = (read_json(run_dir / "cost.json", {}) or {}).get("session")
    if not session or not shutil.which("opencode"):
        return
    try:
        out = subprocess.run(["opencode", "session", "export", session], capture_output=True, text=True, timeout=30)
        if out.returncode == 0:
            write_json(run_dir / "cost.json", parse_export(json.loads(out.stdout)))
    except (subprocess.SubprocessError, ValueError, OSError):
        pass


# ---------------------------------------------------------------- module contract

def profile(ctx: Ctx) -> list[dict]:
    config_lines = len((ROOT / ctx.config["_path"]).read_text(encoding="utf-8").splitlines())
    core_lines = sum(len(p.read_text(encoding="utf-8").splitlines())
                     for p in [ROOT / "harness.py", *sorted((ROOT / "harness").glob("*.py"))])
    lim = limits(ctx.config)
    return [finding(5, "footprint", "low", ctx.config["_path"],
                    f"This use case is {config_lines} lines of YAML on top of {core_lines} lines of shared core. "
                    f"Run limits: {lim['max_sql_calls']} queries, {lim['max_rows']} rows per query, budget {lim['budget_usd']} USD.",
                    status="resolved")]


def check(ctx: Ctx) -> list[dict]:
    out, s, lim = [], summary(ctx.run_dir), limits(ctx.config)
    if s["cost_usd"] is None:
        out.append(finding(5, "cost_unknown", "low", "cost.json",
                           "Model cost was not recorded for this run (python3 harness.py cost --session <OpenCode session ID>).",
                           phase="check"))
    elif s["cost_usd"] > lim["budget_usd"]:
        out.append(finding(5, "budget_exceeded", "medium", "cost.json",
                           f"Model cost {s['cost_usd']} USD is above the budget of {lim['budget_usd']} USD.", phase="check"))
    if s["sql_calls"] >= lim["max_sql_calls"]:
        out.append(finding(5, "query_budget_used", "medium", "evidence.jsonl",
                           f"The query budget of {lim['max_sql_calls']} was used up.", phase="check"))
    return out
