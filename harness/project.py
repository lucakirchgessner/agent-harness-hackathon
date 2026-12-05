"""Project files (usecases/<id>.yaml): list, show, create from a data folder, edit.

A project file is everything the harness knows about one use case: goal, rules, tasks,
unclear points (ask or assume) and the trap checks the generic profiler can not guess.
`project init` writes a first version from the CSV files alone, without a model. A human
(or the UI) completes it with `project set`.

Registered in harness.py as `python3 harness.py project ...`.
"""
from __future__ import annotations

import csv
import json
import re
from datetime import date
from pathlib import Path

import yaml

from .core import ROOT, USECASES, HarnessError, all_configs, load_config, rel_path, table_name
from .cost import DEFAULT_LIMITS

TEXT_FIELDS = ("title", "goal")
LIST_FIELDS = ("scope", "out_of_scope", "rules.always", "rules.never", "risk.forbidden_phrases")
POINT_FIELDS = ("key", "term", "match", "question", "options", "affects", "blocking", "default")
TASK_COLUMNS = {"task_id", "task", "acceptance_criteria"}
IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
GOAL_PLACEHOLDER = "Describe what this project should achieve."

# Order and one-line explanation of the blocks in a project file. Written as comments.
BLOCKS = [
    ("title", "Name shown in the mission and the handover."),
    ("data_dir", "Folder with the CSV files. One table per file. Read only."),
    ("tasks_table", "Table that lists the tasks (task_id, task, acceptance_criteria), if the data brings one."),
    ("goal", "What this project should achieve. Goes into every mission."),
    ("scope", "What belongs to the work."),
    ("out_of_scope", "What the agent must not do in this project."),
    ("rules", "Rules for the agent in this project: always / never. Shown in every mission."),
    ("tasks", "What must be delivered and how the harness verifies it. Without tasks the project takes free requests."),
    ("decision_points", "Unclear points. blocking: true = ask the human once; blocking: false = use `default` as a declared assumption."),
    ("profile", "Trap checks the generic profiler can not guess: keys, relations (orphans), conflicts, custom SQL checks."),
    ("risk", "Phrases (regular expressions) that must never appear in an output."),
    ("limits", "Hard limits per run."),
    ("not_verified", "Shown in the handover under 'not verified'."),
]


# ---------------------------------------------------------------- reading and writing

def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")


def project_path(project_id: str) -> Path:
    return USECASES / f"{project_id}.yaml"


def read_raw(project_id: str) -> dict:
    """The project file as it is on disk (without the fields load_config adds)."""
    config = load_config(project_id)
    return {k: v for k, v in config.items() if k != "id" and not k.startswith("_")}


def write_project(project_id: str, config: dict, header: list[str]) -> Path:
    """Write the file block by block, each with its one-line explanation as a comment."""
    known = [key for key, _ in BLOCKS]
    out = [f"# {line}" for line in header] + [""]
    for key, comment in BLOCKS:
        if key in config:
            out += [f"# {comment}", _dump({key: config[key]}), ""]
    for key in config:                       # blocks this module does not know stay in the file
        if key not in known:
            out += [_dump({key: config[key]}), ""]
    USECASES.mkdir(parents=True, exist_ok=True)
    path = project_path(project_id)
    path.write_text("\n".join(out).rstrip() + "\n", encoding="utf-8")
    load_config(project_id)                  # the file must stay loadable
    return path


def _dump(block: dict) -> str:
    return yaml.safe_dump(block, sort_keys=False, allow_unicode=True, width=110, default_flow_style=False).rstrip()


def summary(config: dict) -> dict:
    points = config.get("decision_points") or []
    rules = config.get("rules") or {}
    folder = config.get("data_dir") or ""
    return {"id": config["id"], "title": config.get("title", config["id"]), "data_dir": folder,
            "data_dir_exists": bool(folder) and (ROOT / folder).is_dir(), "path": config["_path"],
            "tasks": len(config.get("tasks") or {}), "decision_points": len(points),
            "blocking_decision_points": sum(1 for p in points if p.get("blocking", True)),
            "rules": {"always": len(rules.get("always") or []), "never": len(rules.get("never") or [])}}


# ---------------------------------------------------------------- init: a first project file from the CSV files

def read_tables(folder: Path) -> dict[str, dict]:
    """Table name -> header columns and file name. Reads only the header line of each CSV."""
    tables = {}
    for path in sorted(folder.glob("*.csv")):
        try:
            with path.open(newline="", encoding="utf-8-sig", errors="replace") as fh:
                header = next(csv.reader(fh), [])
        except OSError as exc:
            raise HarnessError(f"Can not read {path.name}: {exc}")
        tables[table_name(path)] = {"file": path.name, "path": path, "columns": [c.strip() for c in header]}
    return tables


def detect(folder: Path) -> dict:
    """What can be said about a data folder without a model and without knowing the business."""
    tables = read_tables(folder)
    keys = {t: info["columns"][0] for t, info in tables.items()
            if info["columns"] and info["columns"][0].lower().endswith(("_id", "_ref")) and IDENTIFIER.fullmatch(info["columns"][0])}
    tasks_table, tasks = None, {}
    for t, info in tables.items():
        if TASK_COLUMNS <= {c.lower() for c in info["columns"]}:
            with info["path"].open(newline="", encoding="utf-8-sig", errors="replace") as fh:
                ids = [str(row.get("task_id") or "").strip() for row in csv.DictReader(fh)]
            tasks_table = t
            tasks = {i: {"deliverable": f"One result item (id {i})", "required_fields": ["answer", "evidence"]} for i in ids if i}
            break
    relations = []
    for a, info in tables.items():
        if a == tasks_table:
            continue
        for col in info["columns"]:
            for b, key in keys.items():
                if b != a and b != tasks_table and col == key and col != keys.get(a):
                    relations.append({"from": f"{a}.{col}", "to": f"{b}.{key}"})
    conflicts = []
    for t, info in tables.items():
        cols = {c.lower(): c for c in info["columns"]}
        if "term" in cols and "definition" in cols and IDENTIFIER.fullmatch(info["columns"][0]):
            conflicts.append({"table": t, "group_by": cols["term"], "id": info["columns"][0], "value": cols["definition"]})
    return {"tables": tables, "keys": keys, "tasks_table": tasks_table, "tasks": tasks,
            "relations": relations, "conflicts": conflicts}


def init(folder: str, name: str | None, title: str | None, force: bool) -> None:
    if not folder:
        raise HarnessError("Usage: python3 harness.py project init --data <folder with CSV files> [--name <id>] [--title \"<title>\"]")
    path = (ROOT / folder).resolve()
    if not path.is_dir():
        raise HarnessError(f"Data folder not found: {folder}")
    if not any(path.glob("*.csv")):
        raise HarnessError(f"No CSV files in {folder}. A project needs a folder that contains the CSV files.")
    project_id = slug(name or path.name)
    if not project_id:
        raise HarnessError("The project needs a name: add --name <id> (lowercase letters, digits, underscore).")
    target = project_path(project_id)
    if target.exists() and not force:
        raise HarnessError(f"{rel_path(target)} already exists. Edit it with `project set {project_id} ...`, "
                           "choose another --name, or add --force to overwrite it.")
    for other in all_configs():
        if other["id"] != project_id and other.get("data_dir") and (ROOT / other["data_dir"]).resolve() == path:
            raise HarnessError(f"Project '{other['id']}' ({other['_path']}) already points at this folder. "
                               f"Use it, or edit it with `project set {other['id']} ...`.")
    found = detect(path)
    config = {"title": title or path.name, "data_dir": rel_path(path)}
    if found["tasks_table"]:
        config["tasks_table"] = found["tasks_table"]
    config.update({
        "goal": GOAL_PLACEHOLDER,
        "scope": ["The tasks or the request, answered from the tables in the data folder"],
        "out_of_scope": ["Anything that was not asked for", "Changing the input data",
                         "Deciding unclear points without a human"],
        "rules": {"always": [], "never": []},
        "tasks": found["tasks"],
        "decision_points": [],
        "profile": {"keys": found["keys"], "relations": found["relations"], "conflicts": found["conflicts"]},
        "risk": {"forbidden_phrases": []},
        "limits": dict(DEFAULT_LIMITS),
    })
    written = write_project(project_id, config, [
        f"Project file for '{config['title']}'. Generated by `python3 harness.py project init` on {date.today().isoformat()}",
        "from the CSV files alone (no model). It is a starting point and meant to be edited:",
        f"  python3 harness.py project show {project_id}",
        f"  python3 harness.py project set {project_id} --field goal --text \"...\"",
        "Everything use-case-specific lives in this file. The core in harness/ stays unchanged.",
    ])
    print(f"Created {rel_path(written)}  (project id: {project_id})")
    print(f"  data folder : {config['data_dir']}")
    print(f"  tables      : {len(found['tables'])} ({', '.join(found['tables'])})")
    if found["tasks"]:
        print(f"  tasks       : {len(found['tasks'])} from table {found['tasks_table']} ({', '.join(found['tasks'])})")
    else:
        print("  tasks       : none found. The project takes free requests: mission draft --data <folder> --prompt \"...\"")
    print(f"  keys        : {', '.join(f'{t}.{c}' for t, c in found['keys'].items()) or 'none'}")
    print(f"  relations   : {', '.join(r['from'] + ' -> ' + r['to'] for r in found['relations']) or 'none'}")
    print(f"  conflicts   : {', '.join(c['table'] + ' by ' + c['group_by'] for c in found['conflicts']) or 'none'}")
    print("Still to add by a human: the goal, the rules (always / never) and the unclear points (decision points).")
    print(f"  python3 harness.py project set {project_id} --field goal --text \"<goal>\"")
    print(f"  python3 harness.py project set {project_id} --field rules.never --text \"<one rule per line>\"")
    print(f"  python3 harness.py project set {project_id} --decision-point '{{\"key\": \"{project_id}.<topic>.<detail>\", \"question\": \"...\"}}'")


# ---------------------------------------------------------------- set: edit one thing

def _lines(text: str | None) -> list[str]:
    out = []
    for line in (text or "").replace("\\n", "\n").splitlines():
        line = re.sub(r"^\s*[-*]\s+", "", line).strip()
        if line:
            out.append(line)
    return out


def validate_point(project_id: str, point) -> dict:
    if not isinstance(point, dict):
        raise HarnessError("--decision-point must be a JSON object, e.g. '{\"key\": \"uc1.topic.detail\", \"question\": \"...\"}'")
    unknown = sorted(set(point) - set(POINT_FIELDS))
    if unknown:
        raise HarnessError(f"Unknown field(s) in the decision point: {', '.join(unknown)}. Allowed: {', '.join(POINT_FIELDS)}")
    key, question = str(point.get("key") or "").strip(), " ".join(str(point.get("question") or "").split())
    if not re.fullmatch(r"[a-z0-9_]+(\.[A-Za-z0-9_-]+){2,}", key):
        raise HarnessError(f"Invalid key '{key}'. Use <scope>.<topic>.<detail>, e.g. {project_id}.market.definition")
    if key.split(".", 1)[0] not in (project_id, "shared"):
        raise HarnessError(f"The key must start with '{project_id}.' (this project) or 'shared.' (all projects): {key}")
    if not question:
        raise HarnessError("A decision point needs a `question`: what exactly is unclear?")
    blocking = point.get("blocking", True)
    if not isinstance(blocking, bool):
        raise HarnessError("`blocking` must be true (ask the human) or false (use the default as an assumption).")
    default = " ".join(str(point.get("default") or "").split())
    if not blocking and not default:
        raise HarnessError("A point with blocking: false needs a `default`: the assumption that is used and shown in the handover.")
    clean = {"key": key}
    if point.get("term"):
        clean["term"] = str(point["term"]).strip()
    if point.get("match"):
        try:
            re.compile(str(point["match"]))
        except re.error as exc:
            raise HarnessError(f"`match` is not a valid regular expression: {exc}")
        clean["match"] = str(point["match"])
    clean["question"] = question
    for field in ("options", "affects"):
        value = point.get(field)
        if value in (None, "", []):
            continue
        if not isinstance(value, list):
            raise HarnessError(f"`{field}` must be a list.")
        clean[field] = [str(v).strip() for v in value if str(v).strip()]
    clean["blocking"] = blocking
    if default:
        clean["default"] = default
    return clean


def set_value(project_id: str, field: str | None, text: str | None, point_json: str | None, remove_key: str | None) -> None:
    if not project_id:
        raise HarnessError("Usage: python3 harness.py project set <id> --field <field> --text \"...\" | "
                           "--decision-point '<json>' | --remove-decision-point <key>")
    if sum(x is not None for x in (field, point_json, remove_key)) != 1:
        raise HarnessError("Change one thing per call: --field with --text, or --decision-point, or --remove-decision-point.")
    config = read_raw(project_id)
    if field is not None:
        if field in TEXT_FIELDS:
            value = " ".join((text or "").replace("\\n", "\n").split())
            if not value:
                raise HarnessError(f"--text is required: the {field} can not be empty.")
            config[field] = value
            changed = f"{field} set"
        elif field in LIST_FIELDS:
            entries = _lines(text)
            if field == "risk.forbidden_phrases":
                for phrase in entries:
                    try:
                        re.compile(phrase)
                    except re.error as exc:
                        raise HarnessError(f"Not a valid regular expression: {phrase} ({exc})")
            if "." in field:
                block, name = field.split(".")
                if not isinstance(config.get(block), dict):
                    config[block] = {}
                if block == "rules":         # keep both lists present, in a fixed order
                    config[block] = {"always": config[block].get("always") or [], "never": config[block].get("never") or [],
                                     **{k: v for k, v in config[block].items() if k not in ("always", "never")}}
                config[block][name] = entries
            else:
                config[field] = entries
            changed = f"{field} now has {len(entries)} entr{'y' if len(entries) == 1 else 'ies'}"
        else:
            raise HarnessError(f"Unknown field '{field}'. Use one of: {', '.join(TEXT_FIELDS + LIST_FIELDS)}")
    elif point_json is not None:
        try:
            point = validate_point(project_id, json.loads(point_json))
        except json.JSONDecodeError as exc:
            raise HarnessError(f"--decision-point is not valid JSON: {exc}")
        points = [p for p in (config.get("decision_points") or []) if isinstance(p, dict)]
        existing = next((i for i, p in enumerate(points) if p.get("key") == point["key"]), None)
        if existing is None:
            points.append(point)
        else:
            points[existing] = point
        config["decision_points"] = points
        mode = "ask the human" if point["blocking"] else "assume the default"
        changed = f"decision point {point['key']} {'added' if existing is None else 'replaced'} ({mode})"
    else:
        points = [p for p in (config.get("decision_points") or []) if isinstance(p, dict)]
        kept = [p for p in points if p.get("key") != remove_key]
        if len(kept) == len(points):
            raise HarnessError(f"No decision point with key '{remove_key}' in project '{project_id}'.")
        config["decision_points"] = kept
        changed = f"decision point {remove_key} removed"
    path = write_project(project_id, config, [
        f"Project file for '{config.get('title', project_id)}'.",
        f"Last edited through `python3 harness.py project set` on {date.today().isoformat()}.",
        "Everything use-case-specific lives in this file. The core in harness/ stays unchanged.",
    ])
    print(f"ok: {changed}")
    print(rel_path(path))


# ---------------------------------------------------------------- list and show

def show_text(config: dict) -> str:
    rules = config.get("rules") or {}
    tasks = config.get("tasks") or {}
    points = config.get("decision_points") or []
    profile = config.get("profile") or {}
    out = [f"{config['id']} · {config.get('title', '')}   ({config['_path']})",
           f"Goal: {' '.join(str(config.get('goal', '')).split()) or '-'}",
           f"Data folder: {config.get('data_dir', '-')}"]
    for label, key in (("Scope", "scope"), ("Out of scope", "out_of_scope")):
        out += [f"{label}:"] + [f"  - {e}" for e in config.get(key) or []] if config.get(key) else []
    out.append("Rules:")
    out += [f"  ALWAYS {r}" for r in rules.get("always") or []] + [f"  NEVER  {r}" for r in rules.get("never") or []]
    if not (rules.get("always") or rules.get("never")):
        out.append("  none defined for this project (the general rules in AGENTS.md still apply)")
    out.append(f"Tasks: {len(tasks)}" + (f" (from table {config['tasks_table']})" if config.get("tasks_table") else "")
               + ("" if tasks else "  (none: the project takes free requests with --prompt)"))
    out += [f"  {tid}: {(t or {}).get('deliverable', '')}" for tid, t in tasks.items()]
    out.append(f"Decision points: {len(points)}")
    for p in points:
        mode = "ASK" if p.get("blocking", True) else f"ASSUME: {p.get('default', '')}"
        out.append(f"  [{p.get('key')}] {p.get('question', '')}  ->  {mode}")
    out.append("Trap checks:")
    out += [f"  key        {t}.{c}" for t, c in (profile.get("keys") or {}).items()]
    out += [f"  relation   {r['from']} -> {r['to']}" for r in profile.get("relations") or []]
    out += [f"  conflict   {c['table']} grouped by {c['group_by']}" for c in profile.get("conflicts") or []]
    out += [f"  check      {c.get('id')}: {c.get('type')}" for c in profile.get("checks") or []]
    phrases = (config.get("risk") or {}).get("forbidden_phrases") or []
    if phrases:
        out.append("Forbidden phrases: " + ", ".join(phrases))
    if config.get("limits"):
        out.append("Limits: " + ", ".join(f"{k}={v}" for k, v in config["limits"].items()))
    return "\n".join(out)


# ---------------------------------------------------------------- CLI

def register(subparsers) -> None:
    p = subparsers.add_parser("project", help="project files: list, show, init (create from a data folder), set (edit)")
    p.add_argument("action", choices=["list", "show", "init", "set"])
    p.add_argument("target", nargs="?", help="project id (show, set)")
    p.add_argument("--json", action="store_true", help="list, show: print JSON")
    p.add_argument("--data", help="init: folder with the CSV files")
    p.add_argument("--name", help="init: project id (default: the folder name)")
    p.add_argument("--title", help="init: title (default: the folder name)")
    p.add_argument("--force", action="store_true", help="init: overwrite an existing project file")
    p.add_argument("--field", help="set: " + ", ".join(TEXT_FIELDS + LIST_FIELDS))
    p.add_argument("--text", help="set: the new text; lists take one entry per line")
    p.add_argument("--decision-point", help="set: JSON object, added or replaced by its key")
    p.add_argument("--remove-decision-point", metavar="KEY", help="set: remove the decision point with this key")


def run(args) -> None:
    if args.action == "list":
        entries = [summary(c) for c in all_configs()]
        if args.json:
            print(json.dumps(entries, indent=2, ensure_ascii=False))
            return
        for e in entries:
            print(f"{e['id']:<14} {e['title']:<22} data: {e['data_dir']}  tasks: {e['tasks']}  "
                  f"decision points: {e['decision_points']} ({e['blocking_decision_points']} ask)  "
                  f"rules: {e['rules']['always']} always, {e['rules']['never']} never")
        if not entries:
            print("No project files yet. Create one: python3 harness.py project init --data <folder with CSV files>")
    elif args.action == "show":
        if not args.target:
            raise HarnessError("Usage: python3 harness.py project show <id> [--json]")
        config = load_config(args.target)
        if args.json:
            body = {"id": config["id"], "path": config["_path"],
                    **{k: v for k, v in config.items() if k != "id" and not k.startswith("_")}}
            print(json.dumps(body, indent=2, ensure_ascii=False, default=str))
        else:
            print(show_text(config))
    elif args.action == "init":
        init(args.data or args.target, args.name, args.title, args.force)
    elif args.action == "set":
        set_value(args.target, args.field, args.text, args.decision_point, args.remove_decision_point)
