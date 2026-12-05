"""Shared core: context, finding format, findings store, trace, evidence log, database.

Nothing in here knows a use case. Everything use-case-specific comes from usecases/<uc>.yaml.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
RUNS = Path(os.environ.get("HARNESS_RUNS_DIR") or ROOT / "runs")      # tests use their own folder
USECASES = Path(os.environ.get("HARNESS_USECASES_DIR") or ROOT / "usecases")   # project files; tests use their own
# The knowledge base lives in the repo. HARNESS_KNOWLEDGE_DIR points tests at a separate one.
KNOWLEDGE_DIR = Path(os.environ.get("HARNESS_KNOWLEDGE_DIR") or ROOT / "knowledge")
CURRENT = RUNS / ".current"


class HarnessError(Exception):
    """An error the caller (agent or human) can act on. Printed without a traceback."""


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------- small file helpers

def read_json(path: Path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_jsonl(path: Path, obj: dict) -> None:
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False, default=str) + "\n")


# ---------------------------------------------------------------- config and runs

def load_config(usecase: str) -> dict:
    path = USECASES / f"{usecase}.yaml"
    if not path.exists():
        available = ", ".join(sorted(p.stem for p in USECASES.glob("*.yaml"))) or "none"
        raise HarnessError(f"Unknown use case '{usecase}'. Available: {available}")
    try:
        config = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise HarnessError(f"{rel_path(path)} is not valid YAML: {str(exc).splitlines()[0]}")
    if not isinstance(config, dict):
        raise HarnessError(f"{rel_path(path)} is not a project file: it must be a YAML mapping.")
    config["id"] = usecase
    config["_path"] = rel_path(path)
    return config


def all_configs() -> list[dict]:
    """Every project file that loads. A broken file must not block the others."""
    configs = []
    for candidate in sorted(USECASES.glob("*.yaml")):
        try:
            configs.append(load_config(candidate.stem))
        except HarnessError:
            continue
    return configs


def csv_names(folder: Path) -> frozenset[str]:
    return frozenset(p.name.lower() for p in folder.glob("*.csv"))


def rel_path(path: Path) -> str:
    """Relative to the repo where possible, else absolute. `ROOT / rel_path(p)` always works."""
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path.resolve())


def config_for_data(folder: str) -> dict:
    """The config for a data folder: the project that is configured for it, else a generic one.

    A project matches by path (`matched_by: path`), or, for a copy of its data somewhere else, by
    having exactly the same CSV file names (`matched_by: file names`, only if one project matches).
    A generic config knows nothing about the data. The automatic profiling (duplicates, missing
    values, date formats, spelling variants, personal data, injections) works without any config.
    """
    path = (ROOT / folder).resolve()
    if not path.is_dir():
        raise HarnessError(f"Data folder not found: {folder}")
    if not any(path.glob("*.csv")):
        raise HarnessError(f"No CSV files in {folder}. Point --data at a folder that contains the CSV files.")
    configs = [c for c in all_configs() if c.get("data_dir")]
    for config in configs:
        if (ROOT / config["data_dir"]).resolve() == path:
            config["matched_by"] = "path"
            return config
    names = csv_names(path)
    same = [c for c in configs if (ROOT / c["data_dir"]).is_dir() and csv_names((ROOT / c["data_dir"]).resolve()) == names]
    if len(same) == 1:                   # a copy of a project's data in another place
        config = same[0]
        config.update(data_dir=rel_path(path), matched_by="file names")
        return config
    slug = re.sub(r"[^a-z0-9]+", "_", path.name.lower()).strip("_") or "data"
    return {"id": slug, "title": path.name, "data_dir": rel_path(path), "generic": True,
            "scope": ["The request, answered from the tables listed under Inputs"],
            "out_of_scope": ["Anything that was not asked for", "Changing the input data",
                             "Deciding unclear points without a human"],
            "tasks": {}, "decision_points": [], "profile": {}}


def write_snapshot(run_dir: Path, config: dict) -> dict:
    """Bind a run to the config it was drafted with (runs started with --data or --prompt)."""
    path = run_dir / "usecase.yaml"
    body = {k: v for k, v in config.items() if not k.startswith("_")}
    path.write_text("# Effective configuration of this run, written by `mission draft`. Do not edit.\n"
                    + yaml.safe_dump(body, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    return {**config, "_path": rel_path(path)}


def new_run(usecase: str) -> Path:
    RUNS.mkdir(parents=True, exist_ok=True)
    while True:                       # the name carries the second it was created in
        run_dir = RUNS / f"{usecase}-{datetime.now():%Y%m%d-%H%M%S}"
        try:
            run_dir.mkdir()
            break
        except FileExistsError:
            time.sleep(1)
    CURRENT.write_text(run_dir.name + "\n", encoding="utf-8")
    return run_dir


def current_run(explicit: str | None = None) -> Path:
    # order: --run, then HARNESS_RUN (set by the UI when it starts the agent), then the newest run
    name = explicit or os.environ.get("HARNESS_RUN") or (CURRENT.read_text(encoding="utf-8").strip() if CURRENT.exists() else "")
    if not name:
        raise HarnessError("No run yet. Start one with: python3 harness.py mission draft <usecase>")
    run_dir = RUNS / Path(name).name
    if not run_dir.is_dir():
        raise HarnessError(f"Run folder not found: runs/{Path(name).name}")
    return run_dir


def run_usecase(run_dir: Path) -> str:
    meta = read_json(run_dir / "mission.json")
    if not meta:
        raise HarnessError(f"{run_dir.name} has no mission. Run: python3 harness.py mission draft <usecase>")
    return meta["usecase"]


# ---------------------------------------------------------------- findings (common format)

def finding(problem: int, type: str, severity: str, where: str, what: str, *,
            knowledge_key: str | None = None, evidence: str | None = None,
            status: str = "open", phase: str = "profile", **extra) -> dict:
    """One finding in the common format (concepts/README.md). The id is assigned on save."""
    f = {"id": None, "problem": problem, "type": type, "severity": severity, "where": where,
         "what": what, "knowledge_key": knowledge_key, "evidence": evidence,
         "status": status, "phase": phase}
    f.update({k: v for k, v in extra.items() if v not in (None, [], "")})
    return f


def load_findings(run_dir: Path) -> list[dict]:
    return (read_json(run_dir / "findings.json", {}) or {}).get("findings", [])


def save_findings(run_dir: Path, findings: list[dict]) -> None:
    write_json(run_dir / "findings.json", {"findings": findings})


def replace_findings(run_dir: Path, phase: str, new: list[dict], source: str | None = None) -> list[dict]:
    """Replace all findings of one phase (optionally one source) and give the new ones IDs."""
    def is_old(f):
        return f.get("phase") == phase and (source is None or f.get("source") == source)
    kept = [f for f in load_findings(run_dir) if not is_old(f)]
    n = max([int(f["id"][2:]) for f in kept], default=0)
    for f in new:
        n += 1
        f["id"] = f"F-{n:03d}"
        f["phase"] = phase
        if source:
            f["source"] = source
    save_findings(run_dir, kept + new)
    return new


# ---------------------------------------------------------------- trace and evidence

def trace(run_dir: Path, command: str, outcome: str, **extra) -> None:
    append_jsonl(run_dir / "trace.jsonl", {"ts": now(), "command": command, "outcome": outcome, **extra})


def result_hash(columns: list[str], rows: list) -> str:
    payload = json.dumps([columns, [list(r) for r in rows]], default=str, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def log_evidence(run_dir: Path, sql: str, columns: list[str], rows: list, **extra) -> str:
    """Every query gets an evidence ID. Only the SQL and a hash are stored, never the rows."""
    path = run_dir / "evidence.jsonl"
    eid = f"E-{len(read_jsonl(path)) + 1:03d}"
    append_jsonl(path, {"id": eid, "ts": now(), "sql": sql, "rows": len(rows), "columns": columns,
                        "result_hash": result_hash(columns, rows), **extra})
    return eid


# ---------------------------------------------------------------- results written by the agent

def load_result_items(run_dir: Path) -> list[dict]:
    """result.json plus optional result-*.json parts; each is {"items": [...]} or a list."""
    items: list[dict] = []
    for path in sorted(run_dir.glob("result*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise HarnessError(f"{path.name} is not valid JSON: {exc}")
        part = data.get("items", []) if isinstance(data, dict) else data
        items += [i for i in part if isinstance(i, dict) and i.get("id")]
    for item in items:      # citations may sit in either field: D-xxx are decisions, the rest assumptions
        refs = [str(r) for r in as_list(item.get("knowledge_refs")) + as_list(item.get("assumptions"))]
        item["knowledge_refs"] = [r for r in refs if re.fullmatch(r"D-\d+", r)]
        item["assumptions"] = [r for r in refs if not re.fullmatch(r"D-\d+", r)]
    return items


def as_list(value) -> list:
    if value in (None, ""):
        return []
    return value if isinstance(value, list) else [value]


# ---------------------------------------------------------------- database

def table_name(path: Path) -> str:
    return re.sub(r"\W", "_", path.stem.lower())


def build_db(config: dict, run_dir: Path | None = None):
    """DuckDB in memory. One table per CSV (typed) plus raw.<table> (all text, for profiling).

    After loading, external access is switched off: a query can not read any file,
    so data/ is only reachable through these tables.
    """
    import duckdb

    con = duckdb.connect(":memory:")
    con.execute("CREATE SCHEMA raw")
    data_dir = ROOT / config["data_dir"]
    files = sorted(data_dir.glob("*.csv"))
    if not files:
        raise HarnessError(f"No CSV files in {config['data_dir']}")
    for f in files:
        name, p = table_name(f), str(f).replace("'", "''")
        try:
            con.execute(f"CREATE TABLE raw.{name} AS SELECT * FROM read_csv('{p}', header=true, all_varchar=true, sample_size=-1)")
        except duckdb.Error as exc:
            raise HarnessError(f"Can not read {f.name} as CSV: {str(exc).splitlines()[0]}")
        # Typed table for the agent. Mixed formats in one column (a trap, reported by the profiler) can
        # break type detection: then dates stay text, and as a last resort every column stays text.
        for options in ("", ", auto_type_candidates=['BOOLEAN', 'BIGINT', 'DOUBLE', 'VARCHAR']", ", all_varchar=true"):
            try:
                con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv('{p}', header=true, sample_size=-1{options})")
                break
            except duckdb.Error:
                continue
    # The agent's own results, so aggregations over them are reproducible by SQL too.
    con.execute("CREATE TABLE results(id VARCHAR, task VARCHAR, value DOUBLE, labels VARCHAR[], flags VARCHAR[])")
    if run_dir is not None:
        for item in load_result_items(run_dir):
            try:
                value = float(item.get("value"))
            except (TypeError, ValueError):
                value = None
            con.execute("INSERT INTO results VALUES (?, ?, ?, ?, ?)",
                        [str(item["id"]), str(item.get("task", "")), value,
                         [str(x) for x in as_list(item.get("labels"))],
                         [str(x) for x in as_list(item.get("flags"))]])
    con.execute("SET enable_external_access=false")
    con.execute("SET lock_configuration=true")
    return con


def select(con, sql: str) -> tuple[list[str], list[tuple]]:
    """Run exactly one read-only statement. Used for agent queries and for evidence re-runs."""
    import duckdb

    try:
        statements = con.extract_statements(sql)
        if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
            raise HarnessError("Only a single read-only SELECT statement is allowed.")
        cur = con.execute(statements[0])
        return [d[0] for d in cur.description], cur.fetchall()
    except duckdb.Error as exc:
        raise HarnessError(f"SQL error: {exc}")


def data_tables(con) -> list[str]:
    rows = con.execute("SELECT table_name FROM information_schema.tables "
                       "WHERE table_schema='main' AND table_name <> 'results' ORDER BY 1").fetchall()
    return [r[0] for r in rows]


@dataclass
class Ctx:
    """What every module gets: config, database, run folder, knowledge."""
    usecase: str
    config: dict
    run_dir: Path
    _db: object = field(default=None, repr=False)

    @classmethod
    def for_run(cls, run_dir: Path) -> "Ctx":
        usecase = run_usecase(run_dir)
        snapshot = run_dir / "usecase.yaml"
        if snapshot.exists():         # the run carries its own config (--data / --prompt)
            config = yaml.safe_load(snapshot.read_text(encoding="utf-8")) or {}
            config.update(id=usecase, _path=rel_path(snapshot))
            return cls(usecase, config, run_dir)
        return cls(usecase, load_config(usecase), run_dir)

    @property
    def db(self):
        if self._db is None:
            self._db = build_db(self.config, self.run_dir)
        return self._db

    @property
    def knowledge(self) -> list[dict]:
        from . import knowledge
        return knowledge.load("decisions") + knowledge.load("learnings")

    def query(self, sql: str) -> list[dict]:
        cur = self.db.execute(sql)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]

    def items(self, task_id: str) -> list[dict]:
        """Expected items of a task (from items_sql in the config), else the task itself."""
        sql = (self.config.get("tasks", {}).get(task_id) or {}).get("items_sql")
        if not sql:
            return [{"id": task_id, "text": ""}]
        return [{"id": str(r["id"]), "text": str(r.get("text") or "")} for r in self.query(sql)]
