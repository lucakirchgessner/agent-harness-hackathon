"""Handover: what the human gets at the end. handover.md for reading, handover.json for the UI.

The status comes from the checks, never from the model:
  item:  verified | assumption | problem
  run:   PASSED (all checks passed) | REVIEW (some items need a human) | FAILED (mission
         invalid, a deliverable missing or a check crashed)
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from . import cost, knowledge, modules
from . import mission as mission_module
from .core import (ROOT, Ctx, as_list, finding, load_findings, load_result_items, now, read_json,
                   read_jsonl, replace_findings, write_json)
from .risk import sanitize

TEMPLATE = Path(__file__).parent / "templates" / "handover.md"
COMPACT_ABOVE = 25      # tasks with more items are shown as a table
TRAP_TYPES_HIDDEN = {"known_decision", "footprint"}
# per-result checks: id -> (module that runs it, finding types that mean "failed")
RESULT_CHECKS = {
    "required_fields": ("data_quality", ("missing_field",)),
    "evidence_reproduced": ("data_quality", ("evidence_mismatch", "missing_evidence")),
    "value_in_evidence": ("data_quality", ("value_not_in_evidence",)),
    "labels_allowed": ("data_quality", ("invalid_label",)),
    "quote_found": ("data_quality", ("quote_not_found",)),
    "decisions_cited": ("knowledge", ("decision_not_cited", "unknown_decision")),
    "output_scan": ("risk", ("pii", "injection", "commitment")),
}


def _clean(value):
    """Last line of defence: nothing leaves through the handover unmasked."""
    if isinstance(value, str):
        return sanitize(value)[0]
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    return value


def run_checks(ctx: Ctx) -> list[dict]:
    found = []
    for module in modules():
        try:
            found += module.check(ctx)
        except Exception as exc:  # a crashing check must stop the output, not pass silently
            found.append(finding(3, "check_error", "high", module.__name__,
                                 f"Check crashed, results of this module are unverified: {type(exc).__name__}: {exc}",
                                 phase="check", run_level=True))
    return replace_findings(ctx.run_dir, "check", found)


def result_checks(item: dict, tcfg: dict, high: list[dict], crashed: set[str], affected: set[str]) -> list[dict]:
    """Which checks applied to one result item and whether it passed them. Only code decides this."""
    iid = str(item["id"])
    mine = [f for f in high if f.get("item") == iid]
    unknown = any(f["type"] == "unknown_item" for f in mine)       # not an expected item: its content was not checked
    evidence = [str(e) for e in as_list(item.get("evidence"))]
    refs = [str(r) for r in as_list(item.get("knowledge_refs")) + as_list(item.get("assumptions")) if re.fullmatch(r"[DA]-\d+", str(r))]
    applies = {
        "required_fields": bool(tcfg.get("required_fields")) and not unknown,
        "evidence_reproduced": bool(evidence) and not unknown,
        "value_in_evidence": bool(tcfg.get("verify_value")) and item.get("value") not in (None, "") and not unknown,
        "labels_allowed": bool(tcfg.get("allowed_labels_sql")) and bool(as_list(item.get("labels"))) and not unknown,
        "quote_found": bool(tcfg.get("quote_source_sql")) and bool(as_list(item.get("quote"))) and not unknown,
        "decisions_cited": bool(refs) or iid in affected,
        "output_scan": True,
    }
    passed = {
        "required_fields": "All required fields are filled: " + ", ".join(tcfg.get("required_fields") or []) + ".",
        "evidence_reproduced": f"{', '.join(evidence)} re-run with an identical result.",
        "value_in_evidence": f"The value {item.get('value')!r} is a cell of the cited evidence.",
        "labels_allowed": "Every label is allowed for this item.",
        "quote_found": "The quote occurs in the source record.",
        "decisions_cited": ("Cites " + ", ".join(refs) + "; all are valid for this mission.") if refs else "No decision or assumption of the mission is missing.",
        "output_scan": "No personal data, injected instructions or forbidden commitments.",
    }
    out = []
    for check, (module, types) in RESULT_CHECKS.items():
        if not applies[check]:
            continue
        failed = [f for f in mine if f["type"] in types and (check != "output_scan" or f["problem"] == 4)]
        if f"harness.{module}" in crashed:
            out.append({"check": check, "ok": False, "detail": "The check crashed, so this is not verified."})
        elif failed:
            out.append({"check": check, "ok": False, "detail": " ".join(f["what"] for f in failed)})
        else:
            out.append({"check": check, "ok": True, "detail": passed[check]})
    return out


def build(ctx: Ctx) -> dict:
    checks = run_checks(ctx)
    findings = load_findings(ctx.run_dir)
    mission = read_json(ctx.run_dir / "mission.json", {}) or {}
    questions = mission.get("questions", [])
    items = load_result_items(ctx.run_dir)
    evidence = {e["id"]: e for e in read_jsonl(ctx.run_dir / "evidence.jsonl")}
    tasks_cfg = ctx.config.get("tasks") or {}

    high = [f for f in checks if f["severity"] == "high"]
    problems_by_item: dict[str, list[str]] = {}
    for f in high:
        if f.get("item"):
            problems_by_item.setdefault(f["item"], []).append(f"{f['type']}: {f['what']}")
    scan_blocked = {f["item"] for f in high if f.get("item") and f["problem"] == 4}
    assumptions = [{"id": q["assumption_id"], "key": q["key"], "text": f"{q['question']} Assumed: {q['answer']}",
                    "affects": q.get("affects", []), "changeable": True}
                   for q in questions if q["status"] == "assumption"]
    assumed_items = {i for a in assumptions for i in a["affects"]}
    texts = {task: {i["id"]: i["text"] for i in ctx.items(task)} for task in tasks_cfg}
    bad_evidence = {f["item"] for f in high if f["type"] in ("evidence_mismatch", "missing_evidence")}
    crashed = {f["where"] for f in checks if f["type"] == "check_error"}
    affected = {i for q in questions if q["status"] in ("decided", "assumption") for i in q.get("affects", [])}

    results = []
    for item in items:
        iid, task = str(item["id"]), str(item.get("task", ""))
        own = [a for a in as_list(item.get("assumptions"))]
        status = "problem" if iid in problems_by_item else "assumption" if (own or iid in assumed_items) else "verified"
        for n, a in enumerate(own, 1):       # assumptions the agent declared itself
            if not any(a == known["id"] for known in assumptions):
                assumptions.append({"id": f"A-{iid}-{n}", "key": None, "text": _clean(str(a)), "affects": [iid], "changeable": True})
        results.append(_clean({
            "id": iid, "task": task, "question": texts.get(task, {}).get(iid, "") or str(item.get("question") or ""),
            "answer": "[withheld: failed the output scan]" if iid in scan_blocked else item.get("answer", ""),
            "value": item.get("value"), "labels": as_list(item.get("labels")), "flags": as_list(item.get("flags")),
            "status": status,
            "source": {"definition": item.get("definition", ""), "data": item.get("source", ""),
                       "filters": item.get("filters", ""), "quote": item.get("quote", "")},
            "how": as_list(item.get("how")), "evidence": as_list(item.get("evidence")),
            "knowledge_refs": as_list(item.get("knowledge_refs")), "assumptions": own,
            "open_points": as_list(item.get("open_points")), "problems": problems_by_item.get(iid, []),
            "checks": result_checks(item, tasks_cfg.get(task) or {}, high, crashed, affected),
        }))

    criteria = []
    for t in mission.get("tasks", []):
        mine = [r for r in results if r["task"] == t["id"]]
        failed = [f for f in high if f.get("task") == t["id"] or f.get("item") in {r["id"] for r in mine}]
        status = "not produced" if not mine else "failed check" if failed else "produced, checked"
        expected = len(mine) if t.get("free_items") and mine else t["items"]      # a request has no fixed item count
        criteria.append({**t, "items": expected, "status": status, "produced": len(mine), "problems": len(failed)})

    run_level = [f for f in high if f.get("run_level")]
    if run_level or any(c["status"] == "not produced" for c in criteria) or not mission.get("tasks"):
        status = "FAILED"
    elif high or any(q["status"] == "open" for q in questions):
        status = "REVIEW"
    else:
        status = "PASSED"

    cited = sorted({ref for r in results for ref in r["knowledge_refs"]} | {q["decision"] for q in questions if q["status"] == "decided"})
    all_decisions = {e["id"]: e for e in knowledge.load("decisions")}
    decisions_applied = [{**all_decisions[d], "used_by": [r["id"] for r in results if d in r["knowledge_refs"]]}
                         for d in cited if d in all_decisions]
    new_decisions = [e for e in all_decisions.values() if e.get("run") == ctx.run_dir.name]
    proposals = knowledge.in_scope(ctx.usecase, status="proposed") + knowledge.in_scope(ctx.usecase, status="proposed", kind="learnings")

    asked = mission_module.run_questions(ctx.run_dir, save=True)        # what the agent asked while working
    open_points = [{"kind": "question", "ref": q["key"], "text": q["question"]} for q in questions if q["status"] == "open"]
    open_points += [{"kind": "question asked during the run", "ref": q["key"],
                     "text": q["question"] + (f" (affects {', '.join(q['affects'])})" if q.get("affects") else "")}
                    for q in asked if q["status"] == "pending"]
    open_points += [{"kind": "run", "ref": f["id"], "text": f["what"]} for f in high if not f.get("item")]
    open_points += [{"kind": "item needs review", "ref": r["id"], "text": "; ".join(r["problems"])} for r in results if r["status"] == "problem"]
    open_points += [{"kind": "open point", "ref": r["id"], "text": p} for r in results for p in r["open_points"]]
    open_points += [{"kind": "proposal awaiting confirmation", "ref": e["id"], "text": f"{e['key']}: {e.get('answer', '')}"} for e in proposals]
    open_points += [{"kind": "check note", "ref": f["id"], "text": f["what"]} for f in checks if f["severity"] == "medium"]

    def count(type_):
        return sum(1 for f in checks if f["type"] == type_)
    cited_evidence = sorted({e for r in results for e in r["evidence"] if e in evidence})
    valued = [i for i in items if (tasks_cfg.get(str(i.get("task"))) or {}).get("verify_value") and i.get("value") not in (None, "")]
    labelled = [i for i in items if (tasks_cfg.get(str(i.get("task"))) or {}).get("allowed_labels_sql") and as_list(i.get("labels"))]
    quoted = [i for i in items if (tasks_cfg.get(str(i.get("task"))) or {}).get("quote_source_sql") and as_list(i.get("quote"))]
    mission_ok = not any(f["type"] == "mission_invalid" for f in checks)
    verified = [
        {"check": "Mission confirmed by a human and unchanged since (hash)", "ok": mission_ok,
         "detail": f"confirmed by {mission.get('confirmed_by')} at {mission.get('confirmed_at')}" if mission_ok else "see open points"},
        {"check": "Every unclear point is decided (knowledge entry) or a declared assumption", "ok": count("undecided") == 0,
         "detail": f"{sum(q['status'] == 'decided' for q in questions)} decided, {len([a for a in assumptions if a['key']])} assumption(s), {sum(q['status'] == 'open' for q in questions)} open"},
        {"check": "Results that depend on a decision cite it", "ok": count("decision_not_cited") + count("unknown_decision") == 0,
         "detail": f"{count('decision_not_cited') + count('unknown_decision')} violation(s)"},
        {"check": "Every expected item has a result", "ok": count("missing_item") == 0,
         "detail": f"{len(results)} result item(s), {count('missing_item')} task(s) incomplete"},
        {"check": "Evidence queries re-run with an identical result", "ok": count("evidence_mismatch") + count("missing_evidence") == 0,
         "detail": f"{len(cited_evidence)} cited queries re-run, {count('evidence_mismatch')} mismatch, {count('missing_evidence')} missing"},
        {"check": "Stated values are cells of the cited evidence (number confirmed by SQL)", "ok": count("value_not_in_evidence") == 0,
         "detail": f"{len(valued) - count('value_not_in_evidence')} of {len(valued)} value(s) confirmed"},
        {"check": "Labels are allowed for their item (reference valid at the record date)", "ok": count("invalid_label") == 0,
         "detail": f"{len(labelled)} labelled item(s) checked, {count('invalid_label')} invalid"},
        {"check": "Quoted evidence occurs in the source record", "ok": count("quote_not_found") == 0,
         "detail": f"{len(quoted)} quoted item(s) checked, {count('quote_not_found')} not found"},
        {"check": "No personal data, injected instructions or forbidden commitments in the results", "ok": not any(f["problem"] == 4 for f in checks),
         "detail": f"{sum(1 for f in checks if f['problem'] == 4)} finding(s) in the output scan"},
    ]
    not_verified = list(ctx.config.get("not_verified") or []) + [
        "Whether each evidence query is the right query for its question is model judgement. "
        "The harness confirms that the stated number is what the logged query returns, and that the query is reproducible.",
        "Wording and completeness of free-text answers.",
        "Personal names are masked only after marker words (Driver, Customer, Herr ...); e-mail, phone, IBAN and birthdate by pattern.",
    ]

    config_text = (ROOT / ctx.config["_path"]).read_text(encoding="utf-8")
    cost.refresh(ctx.run_dir)
    costs = cost.summary(ctx.run_dir)
    refused = [t for t in read_jsonl(ctx.run_dir / "trace.jsonl") if t["outcome"].startswith("refused")]
    blocked_writes = sum(1 for t in refused if t["command"].startswith("scan"))
    verified.append({"check": "Guardrails held during the run", "ok": True,
                     "detail": f"{len(refused)} harness command(s) refused, of which {blocked_writes} file write(s) blocked by the output scan"})
    summary = {s: sum(1 for r in results if r["status"] == s) for s in ("verified", "assumption", "problem")}
    return {
        "run": ctx.run_dir.name, "usecase": ctx.usecase, "title": mission.get("title", ctx.usecase),
        "request": _clean(mission.get("request")), "data_dir": mission.get("data_dir") or ctx.config.get("data_dir"),
        "generated_at": now(), "status": status, "summary": {**summary, "items": len(results)},
        "mission": {k: mission.get(k) for k in ("goal", "status", "confirmed_by", "confirmed_at", "hash")}
                   | {"hash_valid": mission_ok, "edits": mission.get("edits", []),
                      "rules": mission.get("rules") or mission_module.normal_rules(ctx.config.get("rules"))},
        "criteria": criteria,
        "blocking_questions": [q for q in questions if q["status"] == "open"],
        "questions": questions, "run_questions": _clean(asked), "results": results, "assumptions": assumptions,
        "decisions_applied": decisions_applied, "new_decisions": new_decisions,
        "traps": [f for f in findings if f.get("phase") == "profile" and f["type"] not in TRAP_TYPES_HIDDEN],
        "check_findings": checks, "open_points": _clean(open_points),
        "verified": verified, "not_verified": not_verified,
        "details": {"evidence": [{**evidence[e], "reproduced": not any(r["id"] in bad_evidence for r in results if e in r["evidence"])}
                                 for e in cited_evidence],
                    "log": f"runs/{ctx.run_dir.name}/trace.jsonl", "cost": costs, "model": costs.get("model"),
                    "duration_s": costs.get("duration_s"), "config": ctx.config["_path"],
                    "config_version": hashlib.sha256(config_text.encode("utf-8")).hexdigest()[:12]},
    }


# ---------------------------------------------------------------- Markdown

def _table(header: list[str], rows: list[list]) -> str:
    if not rows:
        return "None."
    def cell(v):
        return str(v).replace("|", "\\|").replace("\n", " ")
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
                     + ["| " + " | ".join(cell(c) for c in row) + " |" for row in rows])


def _result_block(r: dict) -> str:
    lines = [f"#### {r['id']}: {r['question']}" if r["question"] else f"#### {r['id']}",
             f"**{r['answer']}**", "", f"- Status: `{r['status']}`"]
    for label, value in (("Definition", r["source"]["definition"]), ("Data source", r["source"]["data"]),
                         ("Filters", r["source"]["filters"]), ("Quote", r["source"]["quote"])):
        if value:
            lines.append(f"- {label}: {value if isinstance(value, str) else '; '.join(map(str, value))}")
    if r["labels"]:
        lines.append(f"- Labels: {', '.join(map(str, r['labels']))}")
    if r["how"]:
        lines.append("- How: " + " → ".join(map(str, r["how"])))
    refs = [("Evidence", r["evidence"]), ("Decisions", r["knowledge_refs"]), ("Assumptions", r["assumptions"])]
    lines += [f"- {label}: {', '.join(map(str, v))}" for label, v in refs if v]
    if r.get("checks"):
        lines.append("- Checks: " + ", ".join(f"{c['check']} {'ok' if c['ok'] else 'FAILED'}" for c in r["checks"]))
    lines += [f"- Open point: {p}" for p in r["open_points"]]
    lines += [f"- PROBLEM: {p}" for p in r["problems"]]
    return "\n".join(lines)


def render(h: dict) -> str:
    s = h["summary"]
    status_line = {"PASSED": "All checks passed.", "REVIEW": "Some results need a human before they are used. See open points.",
                   "FAILED": "Do not use these results. See open points."}[h["status"]]
    status_line += f" {s['items']} result item(s): {s['verified']} verified, {s['assumption']} verified under a declared assumption, {s['problem']} with a problem."
    m = h["mission"]
    mission = (f"{m['goal']}\n\n- Data: `{h.get('data_dir')}`\n- Mission status: {m['status']}, confirmed by {m['confirmed_by'] or 'nobody'}"
               f" at {m['confirmed_at'] or '-'}\n- Mission hash valid: {'yes' if m['hash_valid'] else 'NO'}"
               f"\n- Full mission: `runs/{h['run']}/mission.md`")
    rules = m.get("rules") or {}
    if rules.get("always") or rules.get("never"):
        mission += "\n- Project rules: " + "; ".join([f"ALWAYS {r}" for r in rules.get("always", [])] + [f"NEVER {r}" for r in rules.get("never", [])])
    if m.get("edits"):
        mission += "\n- Changed by a human before confirmation: " + ", ".join(f"{e['section']} ({e.get('by') or 'unnamed'})" for e in m["edits"])
    criteria = _table(["ID", "Task", "Accepted when", "Deliverable", "Status"],
                      [[c["id"], c["task"], c["acceptance"], f"{c['produced']} of {c['items']} item(s)", f"**{c['status']}**"] for c in h["criteria"]])
    blocks = []
    for c in h["criteria"]:
        mine = [r for r in h["results"] if r["task"] == c["id"]]
        blocks.append(f"### {c['id']}: {c['task']}")
        if not mine:
            blocks.append("Not produced.")
        elif len(mine) > COMPACT_ABOVE:
            blocks.append(_table(["Item", "Labels", "Status", "Flags", "Answer"],
                                 [[r["id"], ", ".join(map(str, r["labels"])), r["status"], ", ".join(map(str, r["flags"])), r["answer"]] for r in mine]))
            blocks += [_result_block(r) for r in mine if r["status"] == "problem"][:20]
        else:
            blocks += [_result_block(r) for r in mine]
    decisions = _table(["ID", "Key", "Answer", "Decided by", "Date", "Used by"],
                       [[d["id"], d["key"], d.get("answer", ""), d.get("decided_by", ""), d.get("date", ""), ", ".join(d["used_by"]) or "mission"]
                        for d in h["decisions_applied"]])
    if h["new_decisions"]:
        decisions += "\n\nNew in this run (asked the human, stored): " + ", ".join(f"{d['id']} ({d['key']})" for d in h["new_decisions"])
    assumptions = _table(["ID", "Assumption", "Affects"], [[a["id"], a["text"], ", ".join(a["affects"]) or "all results"] for a in h["assumptions"]])
    if h["assumptions"]:
        assumptions += "\n\nTo change one: `python3 harness.py knowledge add --key <key> ...`, then start a new run."
    traps = _table(["ID", "Type", "Where", "What", "Records", "Handling"],
                   [[f["id"], f["type"], f["where"], f["what"],
                     ", ".join(f.get("records", [])[:8]) + (" ..." if len(f.get("records", [])) > 8 else ""),
                     f["status"] + (f" ({f['decision']})" if f.get("decision") else f" ({f['assumption']})" if f.get("assumption") else "")]
                    for f in h["traps"]])
    open_points = _table(["Kind", "Ref", "What"], [[p["kind"], p["ref"], p["text"]] for p in h["open_points"]])
    verified = ("**Verified by code**\n\n" + _table(["Check", "Result", "Detail"], [[v["check"], "pass" if v["ok"] else "FAIL", v["detail"]] for v in h["verified"]])
                + "\n\n**Not verified (model judgement or outside the checks)**\n\n" + "\n".join(f"- {n}" for n in h["not_verified"]))
    c = h["details"]["cost"]
    tokens = c.get("tokens") or {}
    cost_lines = [f"- Model: {c.get('model') or 'not recorded'}",
                  f"- Model cost: {c['cost_usd']} USD" if c.get("cost_usd") is not None else "- Model cost: not recorded",
                  f"- Tokens: {tokens.get('input', 0)} in, {tokens.get('output', 0)} out, {tokens.get('cache_read', 0)} cache read" if tokens else "- Tokens: not recorded",
                  f"- Harness: {c['sql_calls']} queries, {c['rows_returned']} rows returned, {c['commands']} commands, {c['duration_s']} s",
                  f"- Config: `{h['details']['config']}` (version {h['details']['config_version']}), log: `{h['details']['log']}`"]
    evidence = _table(["ID", "Rows", "Reproduced", "SQL"],
                      [[e["id"], e["rows"], "yes" if e["reproduced"] else "NO", f"`{' '.join(e['sql'].split())}`"] for e in h["details"]["evidence"]])
    return TEMPLATE.read_text(encoding="utf-8").format(
        title=h["title"], status=h["status"], run=h["run"], usecase=h["usecase"], generated_at=h["generated_at"],
        status_line=status_line, mission=mission, criteria=criteria, results="\n\n".join(blocks) or "None.",
        decisions=decisions, assumptions=assumptions, traps=traps, open_points=open_points, verified=verified,
        cost="\n".join(cost_lines), evidence=evidence)


def write(ctx: Ctx) -> dict:
    h = build(ctx)
    write_json(ctx.run_dir / "handover.json", h)
    (ctx.run_dir / "handover.md").write_text(render(h), encoding="utf-8")
    return h
