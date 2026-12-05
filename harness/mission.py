"""Problem 1: the mission. Draft from the config, gate, human confirmation, freeze with a hash.

One use case = one mission. It lists every task with its acceptance criterion and
deliverable, and every unclear point with its status:
  DECIDED D-xxx   a confirmed knowledge entry exists (never asked again)
  ASSUMPTION A-xx not blocking, the configured default is used and shown in the handover
  OPEN            a human must answer before the mission can be confirmed
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import time
from pathlib import Path

import yaml

from . import knowledge
from .core import (ROOT, Ctx, HarnessError, config_for_data, data_tables, finding, load_config, load_findings, now,
                   read_json, save_findings, write_json)
from .risk import mask_pii

TEMPLATE = Path(__file__).parent / "templates" / "mission.md"
REQUIRED_SECTIONS = ["Goal", "Scope", "Out of scope", "Inputs", "Acceptance criteria", "Deliverables"]
RUN_FILES = re.compile(r"^(mission\.(md|json)|findings\.json|evidence\.jsonl|trace\.jsonl|result.*\.json|"
                       r"handover\.(md|json)|cost\.json|agent\.(log|pid)|usecase\.yaml|questions\.jsonl)$")
EDITABLE_SECTIONS = ["Goal", "Scope", "Out of scope", "Rules"]     # what a human may change before confirming
NO_RULES = "- none (only the general rules in AGENTS.md apply)"


REQUEST_TASK = "REQ-1"
REQUEST_ACCEPTANCE = ("Every answer states the definition, data source and filters used and cites the evidence query. "
                      "Every number is a cell of that query. Unclear points are asked or declared as assumptions.")
REQUEST_DELIVERABLE = ("One result item per question in the request (ids A1, A2, ...), each with question, answer, "
                       "value, definition, source, filters and evidence")


# ---------------------------------------------------------------- which config a new run uses

def _relevant(point: dict, prompt: str) -> bool:
    """Does a decision point matter for a free request?
    `match` decides if present. A point bound to items of the standard task list (`affects`) is kept
    when its term occurs in the request. A point with neither is a general handling rule and stays."""
    if point.get("match"):
        return bool(re.search(point["match"], prompt, re.IGNORECASE))
    if point.get("affects"):
        words = re.findall(r"\w+", str(point.get("term") or ""))
        if not words:
            return True
        pattern = r"\W+".join(r"\b" + re.escape(re.sub(r"(ing|es|s)$", "", w) if len(w) > 4 else w) + r"\w*" for w in words)
        return bool(re.search(pattern, prompt, re.IGNORECASE))
    return True


def request_config(config: dict, prompt: str) -> dict:
    """The effective config for a request in the user's own words: one task (REQ-1) with free
    result items, and only the decision points that matter for this request."""
    cfg = copy.deepcopy(config)
    cfg.pop("tasks_table", None)
    cfg.pop("not_verified", None)                # notes about the standard tasks do not apply
    cfg["request"] = cfg["goal"] = prompt
    cfg["scope"] = ["The request, answered from the tables listed under Inputs"]
    cfg["tasks"] = {REQUEST_TASK: {"task": prompt, "acceptance": REQUEST_ACCEPTANCE, "deliverable": REQUEST_DELIVERABLE,
                                   "required_fields": ["answer", "evidence"], "verify_value": True, "free_items": True}}
    kept, irrelevant = [], []
    for point in cfg.get("decision_points") or []:
        if _relevant(point, prompt):
            kept.append({k: v for k, v in point.items() if k not in ("match", "affects")})
        else:
            irrelevant.append(point["key"])
    cfg["decision_points"], cfg["irrelevant_keys"] = kept, irrelevant
    return cfg


def effective_config(usecase: str | None, data: str | None, prompt: str | None) -> tuple[dict, bool]:
    """Returns (config, snapshot). snapshot=True means the run stores its config in usecase.yaml."""
    prompt = " ".join((prompt or "").split())
    if prompt:
        prompt = mask_pii(prompt)[0]             # the request goes into the mission the model reads
    if usecase:
        config = load_config(usecase)
        if data:                                 # a configured use case pointed at another copy of its data
            config["data_dir"] = config_for_data(data)["data_dir"]
    elif data:
        config = config_for_data(data)
    elif prompt:
        raise HarnessError("--prompt needs data: add --data <folder with CSV files> or a use case, "
                           "e.g. python3 harness.py mission draft --data data/UC1_sales_kpis --prompt \"...\"")
    else:
        raise HarnessError("Usage: python3 harness.py mission draft <usecase> | --data <folder> --prompt \"<request>\"")
    if prompt:
        config = request_config(config, prompt)
    elif config.get("generic"):
        raise HarnessError("This folder has no use case configuration, so the harness does not know the tasks. "
                           "Say what you want: add --prompt \"<request>\".")
    return config, bool(data or prompt)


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
    irrelevant = set(ctx.config.get("irrelevant_keys") or [])      # not touched by this request
    for f in findings:
        key = f.get("knowledge_key")
        if not key or key in irrelevant or f["type"] in ("known_decision", "proposal_unconfirmed"):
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


def normal_rules(rules) -> dict:
    """Project rules as {"always": [...], "never": [...]}, whatever the config holds."""
    rules = rules if isinstance(rules, dict) else {}
    return {kind: [" ".join(str(r).split()) for r in (rules.get(kind) or []) if str(r).strip()] for kind in ("always", "never")}


def rules_body(rules: dict) -> str:
    """The Rules section: one line per rule, binding for the run in addition to AGENTS.md."""
    lines = [f"- ALWAYS: {r}" for r in rules["always"]] + [f"- NEVER: {r}" for r in rules["never"]]
    return "\n".join(lines) or NO_RULES


def parse_rules(body: str) -> dict:
    rules = {"always": [], "never": []}
    for line in body.splitlines():
        if m := re.match(r"^\s*-?\s*(ALWAYS|NEVER)\s*:\s*(\S.*)$", line, re.IGNORECASE):
            rules[m.group(1).lower()].append(m.group(2).strip())
    return rules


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
        "rules": rules_body(normal_rules(cfg.get("rules"))),
        "inputs": _bullets([f"{t} ({n} rows)" for t, n in counts.items()]),
        "criteria": _bullets([f"{t['id']}: {t['task']} Accepted when: {t['acceptance']}" for t in tasks]),
        "deliverables": _bullets([f"{t['id']}: {t['deliverable']}" for t in tasks]),
        "questions": "\n".join(_question_line(q) for q in questions) or "- none",
        "decisions": _bullets([f"{e['id']} {e['key']}: {e.get('answer', '')} (decided by {e.get('decided_by', '?')}, {e.get('date', '?')})"
                               for e in decisions]),
        "hints": _bullets([f"{e['id']} {e['key']}: {e.get('answer', '')}" for e in learnings]),
    }


def _tasks(ctx: Ctx) -> list[dict]:
    """Tasks and acceptance criteria: from the data set's own task table, or inline in the
    config (a request in the user's words)."""
    cfg_tasks = ctx.config.get("tasks") or {}
    table = {}
    if ctx.config.get("tasks_table"):
        rows = ctx.query(f"SELECT task_id, task, acceptance_criteria FROM {ctx.config['tasks_table']} ORDER BY 1")
        table = {r["task_id"]: r for r in rows}
    order = [t for t in table if t in cfg_tasks] + [t for t in cfg_tasks if t not in table]
    tasks = []
    for task_id in order:
        tcfg, row = cfg_tasks[task_id] or {}, table.get(task_id, {})
        text = tcfg.get("task") or row.get("task")
        if not text:
            continue
        free = bool(tcfg.get("free_items"))
        n = 1 if free else len(ctx.items(task_id))
        suffix = " (in result.json)" if free else f" ({n} item(s) in result.json)"
        tasks.append({"id": task_id, "task": text, "acceptance": tcfg.get("acceptance") or row.get("acceptance_criteria", ""),
                      "deliverable": tcfg.get("deliverable", "one result item") + suffix, "items": n,
                      **({"free_items": True} if free else {})})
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


def _set_section(text: str, title: str, body: str, after: str | None = None) -> str:
    """Replace the body of a section. With `after`, a missing section is inserted behind that one."""
    pattern = rf"(^## {re.escape(title)}\n).*?(?=^## |\Z)"
    if after and not re.search(pattern, text, flags=re.MULTILINE | re.DOTALL):
        return re.sub(rf"(^## {re.escape(after)}\n.*?)(?=^## |\Z)", lambda m: m.group(1) + f"## {title}\n{body}\n\n",
                      text, count=1, flags=re.MULTILINE | re.DOTALL)
    return re.sub(pattern, lambda m: m.group(1) + body + "\n\n", text, count=1, flags=re.MULTILINE | re.DOTALL)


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
        "request": ctx.config.get("request"), "data_dir": ctx.config.get("data_dir"),
        "rules": normal_rules(ctx.config.get("rules")),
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


# ---------------------------------------------------------------- the human changes the draft

def set_section(run_dir: Path, section: str, text: str, by: str | None = None) -> tuple[str, list[str]]:
    """Replace Goal, Scope, Out of scope or Rules of a draft. Returns (section title, gate problems).
    The tasks, their criteria and the unclear points are not editable: the checks are bound to them."""
    title = next((t for t in EDITABLE_SECTIONS if t.lower() == " ".join(section.split()).lower()), None)
    if title is None:
        raise HarnessError(f"Section '{section}' can not be changed. Editable: {', '.join(EDITABLE_SECTIONS)}. "
                           "Acceptance criteria, Deliverables, Inputs, Open questions and Known decisions come from "
                           "the task list, the data and the knowledge base.")
    front, _, md = parse(run_dir)
    if front.get("status") != "draft":
        raise HarnessError("The mission is confirmed and frozen. A changed request needs a new mission.")
    lines = [line.rstrip() for line in text.replace("\\n", "\n").strip().splitlines() if line.strip()]
    if title == "Goal":
        body = "\n".join(lines)
    elif title == "Rules":
        rules = parse_rules("\n".join(lines))
        other = [line if line.startswith("- ") else f"- {line}" for line in lines
                 if not re.match(r"^\s*-?\s*(ALWAYS|NEVER)\s*:", line, re.IGNORECASE) and not line.startswith("- none")]
        body = "\n".join(([rules_body(rules)] if rules["always"] or rules["never"] else []) + other) or NO_RULES
    else:
        body = "\n".join(line if line.startswith("- ") else f"- {line.lstrip('-* ')}" for line in lines)
    md = _set_section(md, title, body, after="Out of scope" if title == "Rules" else None)
    (run_dir / "mission.md").write_text(md, encoding="utf-8")
    meta = read_json(run_dir / "mission.json", {}) or {}
    if title == "Goal":
        meta["goal"] = body
    elif title == "Rules":
        meta["rules"] = parse_rules(body)
    meta.setdefault("edits", []).append({"ts": now(), "section": title, "by": by or None})
    write_json(run_dir / "mission.json", meta)
    return title, gate(run_dir)


# ---------------------------------------------------------------- questions during the run

def run_questions(run_dir: Path, save: bool = False) -> list[dict]:
    """Questions the agent asked while working (questions.jsonl). A pending question whose key
    has a confirmed decision by now counts as answered."""
    path = run_dir / "questions.jsonl"
    entries, changed = [], False
    if path.exists():
        entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    for e in entries:
        if e.get("status") == "pending" and (entry := knowledge.lookup(e["key"])):
            e.update(status="answered", decision=entry["id"])
            changed = True
    if save and changed:
        _write_questions(run_dir, entries)
    return entries


def _write_questions(run_dir: Path, entries: list[dict]) -> None:
    (run_dir / "questions.jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), encoding="utf-8")


def ask(run_dir: Path, key: str, question: str, options: list[str], affects: list[str], wait: float) -> tuple[dict | None, dict | None]:
    """The agent asks the human while it works. Returns (question entry, decision or None).
    The question is written down first, then the harness waits for an answer in the knowledge base."""
    verify(run_dir)                                   # only inside a confirmed, unchanged mission
    knowledge.check_key(key)
    if decision := knowledge.lookup(key):             # already decided: nothing to ask
        entries = run_questions(run_dir, save=True)
        return next((e for e in entries if e["key"] == key), None), decision
    if not " ".join(question.split()):
        raise HarnessError("--question is required: say what the human has to decide.")
    entries = run_questions(run_dir)
    entry = next((e for e in entries if e["key"] == key), None)
    if entry is None:                                 # the same key asked again reuses its entry
        entry = {"id": f"RQ-{len(entries) + 1:02d}", "ts": now(), "key": key, "question": mask_pii(" ".join(question.split()))[0],
                 "options": options, "affects": affects, "status": "pending", "decision": None}
        entries.append(entry)
        _write_questions(run_dir, entries)
    deadline = time.time() + wait
    while True:
        if decision := knowledge.lookup(key):
            entries = run_questions(run_dir, save=True)
            return next(e for e in entries if e["key"] == key), decision
        if time.time() >= deadline:
            return entry, None
        time.sleep(min(2.0, max(0.1, deadline - time.time())))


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
