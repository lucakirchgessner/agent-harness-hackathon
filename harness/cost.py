"""Problem 5: cost, tools and prompts grow with every use case.

The harness keeps them flat: one core for every use case (footprint finding), a hard
query budget per run (enforced in `sql`), and the real model cost in the handover
(taken from the OpenCode session export, see record()).
"""
from __future__ import annotations

import json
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


def record(run_dir: Path, export_path: Path) -> dict:
    """Read an OpenCode session export (JSON) and store model, tokens and cost in cost.json.

    The export format differs between OpenCode versions, so this walks the whole document
    and sums every assistant message that carries `cost` and `tokens`.
    """
    data = json.loads(export_path.read_text(encoding="utf-8"))
    total = {"cost_usd": 0.0, "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0},
             "model": None, "messages": 0, "source": "opencode session export"}

    def walk(node):
        if isinstance(node, dict):
            tokens = node.get("tokens")
            if isinstance(tokens, dict) and ("input" in tokens or "output" in tokens):
                total["messages"] += 1
                total["cost_usd"] += float(node.get("cost") or 0)
                for key in ("input", "output", "reasoning"):
                    total["tokens"][key] += int(tokens.get(key) or 0)
                cache = tokens.get("cache") or {}
                total["tokens"]["cache_read"] += int(cache.get("read") or 0)
                total["tokens"]["cache_write"] += int(cache.get("write") or 0)
                model = node.get("modelID") or node.get("model")
                if isinstance(model, dict):
                    model = model.get("modelID") or model.get("id")
                if model:
                    total["model"] = str(model)
                return
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(data)
    total["cost_usd"] = round(total["cost_usd"], 4)
    write_json(run_dir / "cost.json", total)
    return total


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
                           "Model cost was not recorded for this run (python3 harness.py cost --export <session export>).",
                           phase="check"))
    elif s["cost_usd"] > lim["budget_usd"]:
        out.append(finding(5, "budget_exceeded", "medium", "cost.json",
                           f"Model cost {s['cost_usd']} USD is above the budget of {lim['budget_usd']} USD.", phase="check"))
    if s["sql_calls"] >= lim["max_sql_calls"]:
        out.append(finding(5, "query_budget_used", "medium", "evidence.jsonl",
                           f"The query budget of {lim['max_sql_calls']} was used up.", phase="check"))
    return out
