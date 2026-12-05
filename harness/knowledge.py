"""Problem 2: knowledge. Decisions and learnings as Markdown with fixed, parsable fields.

knowledge/decisions.md   D-entries, lookup by key, only `confirmed` entries are applied
knowledge/learnings.md   L-entries, hints for the next run
"""
from __future__ import annotations

import re
from datetime import date

from .core import KNOWLEDGE_DIR, Ctx, HarnessError, finding, load_result_items, read_json

FILES = {"decisions": ("decisions.md", "D", "Decisions"), "learnings": ("learnings.md", "L", "Learnings")}
FIELDS = ["question", "answer", "reason", "source", "decided_by", "date", "status", "scope", "run", "superseded_by"]
HEAD = re.compile(r"^## ([DL]-\d+) (\S+)\s*$")
LINE = re.compile(r"^- (\w+): ?(.*)$")


def load(kind: str = "decisions") -> list[dict]:
    path = KNOWLEDGE_DIR / FILES[kind][0]
    entries: list[dict] = []
    if not path.exists():
        return entries
    for line in path.read_text(encoding="utf-8").splitlines():
        if m := HEAD.match(line):
            entries.append({"id": m.group(1), "key": m.group(2)})
        elif entries and (m := LINE.match(line)):
            entries[-1][m.group(1)] = m.group(2).strip()
    return entries


def save(kind: str, entries: list[dict]) -> None:
    filename, _, title = FILES[kind]
    KNOWLEDGE_DIR.mkdir(exist_ok=True)
    out = [f"# {title}", "",
           "Fixed format, parsed by `harness.py knowledge`. One entry per unclear point, lookup by key.",
           "Only entries with `status: confirmed` are applied. Entries are never deleted, only superseded.", ""]
    for e in entries:
        out.append(f"## {e['id']} {e['key']}")
        out += [f"- {f}: {e[f]}" for f in FIELDS if e.get(f)]
        out.append("")
    (KNOWLEDGE_DIR / filename).write_text("\n".join(out), encoding="utf-8")


def scope_of(key: str) -> str:
    return key.split(".", 1)[0]


def lookup(key: str, status: str = "confirmed") -> dict | None:
    """The newest entry for a key with the given status, or None."""
    matches = [e for e in load("decisions") if e["key"] == key and e.get("status") == status]
    return matches[-1] if matches else None


def in_scope(usecase: str, status: str = "confirmed", kind: str = "decisions") -> list[dict]:
    return [e for e in load(kind) if e.get("status") == status and e.get("scope") in (usecase, "shared")]


def check_key(key: str) -> None:
    if not re.fullmatch(r"[a-z0-9_]+(\.[A-Za-z0-9_-]+)+", key or ""):
        raise HarnessError(f"Invalid key '{key}'. Use <scope>.<topic>.<detail>, e.g. uc1.market.definition")


def write_entry(kind: str, key: str, status: str, **fields) -> dict:
    """Add an entry. A new confirmed decision supersedes the older confirmed one for the same key."""
    check_key(key)
    for required in ("answer", "reason", "source"):
        if not (fields.get(required) or "").strip():
            raise HarnessError(f"--{required} is required: without it nobody can see why this was decided.")
    entries = load(kind)
    prefix = FILES[kind][1]
    new_id = f"{prefix}-{max([int(e['id'][2:]) for e in entries], default=0) + 1:03d}"
    if status == "confirmed":
        for e in entries:
            if e["key"] == key and e.get("status") == "confirmed":
                e["status"], e["superseded_by"] = "superseded", new_id
    entry = {"id": new_id, "key": key, "date": date.today().isoformat(), "status": status,
             "scope": fields.pop("scope", None) or scope_of(key)}
    entry.update({k: " ".join(str(v).split()) for k, v in fields.items() if v})
    entries.append(entry)
    save(kind, entries)
    return entry


def confirm(entry_id: str, decided_by: str) -> dict:
    kind = "learnings" if entry_id.startswith("L-") else "decisions"
    entries = load(kind)
    target = next((e for e in entries if e["id"] == entry_id), None)
    if target is None:
        raise HarnessError(f"No entry {entry_id}")
    for e in entries:
        if e["key"] == target["key"] and e.get("status") == "confirmed" and e is not target:
            e["status"], e["superseded_by"] = "superseded", entry_id
    target.update(status="confirmed", decided_by=decided_by, date=date.today().isoformat())
    save(kind, entries)
    return target


def format_entry(e: dict) -> str:
    return "\n".join([f"{e['id']} {e['key']}"] + [f"  {f}: {e[f]}" for f in FIELDS if e.get(f)])


# ---------------------------------------------------------------- module contract

def profile(ctx: Ctx) -> list[dict]:
    """Before the agent works: which knowledge applies, which proposals wait for a human."""
    findings = []
    for e in in_scope(ctx.usecase):
        findings.append(finding(2, "known_decision", "low", f"knowledge/decisions.md: {e['id']}",
                                f"Applies to this run: {e['key']} = {e.get('answer', '')}",
                                knowledge_key=e["key"], status="resolved_by_knowledge", decision=e["id"]))
    for e in in_scope(ctx.usecase, status="proposed"):
        findings.append(finding(2, "proposal_unconfirmed", "medium", f"knowledge/decisions.md: {e['id']}",
                                f"Proposed, not applied until a human confirms it: {e['key']} = {e.get('answer', '')}",
                                knowledge_key=e["key"], decision=e["id"]))
    return findings


def check(ctx: Ctx) -> list[dict]:
    """After the agent worked: every unclear point is decided or an explicit assumption,
    and every result affected by a decision cites it."""
    findings = []
    mission = read_json(ctx.run_dir / "mission.json", {}) or {}
    confirmed = {e["id"] for e in load("decisions") if e.get("status") == "confirmed"}
    items = {str(i["id"]): i for i in load_result_items(ctx.run_dir)}
    for q in mission.get("questions", []):
        if q["status"] == "open":
            findings.append(finding(2, "undecided", "high", f"mission: {q['key']}",
                                    "Unclear point has neither a confirmed decision nor a declared assumption.",
                                    knowledge_key=q["key"], phase="check"))
            continue
        ref = q.get("decision") or q.get("assumption_id")
        field = "knowledge_refs" if q["status"] == "decided" else "assumptions"
        for item_id in q.get("affects", []):
            item = items.get(item_id)
            if item is not None and ref not in [str(x) for x in (item.get(field) or [])]:
                findings.append(finding(2, "decision_not_cited", "high", f"result: item {item_id}",
                                        f"Result depends on {q['key']} but does not cite {ref} in '{field}'.",
                                        knowledge_key=q["key"], phase="check", item=item_id))
    assumption_ids = {q["assumption_id"] for q in mission.get("questions", []) if q["status"] == "assumption"}
    for item in items.values():
        unknown = [r for r in item["knowledge_refs"] if r not in confirmed]
        unknown += [a for a in item["assumptions"] if re.fullmatch(r"A-\d+", a) and a not in assumption_ids]
        for ref in unknown:
            findings.append(finding(2, "unknown_decision", "high", f"result: item {item['id']}",
                                    f"Cites {ref}, which is neither a confirmed decision nor an assumption of this mission.",
                                    phase="check", item=str(item["id"])))
    return findings
