"""Problem 3: results that look plausible but are wrong.

profile(): finds traps in the data before the agent works. Automatic for every CSV:
duplicates, missing values, mixed date formats, spelling variants. From the config:
orphans (relations), conflicting definitions (conflicts), custom SQL checks (checks).

check(): verifies the agent's results against evidence. Self-report is not evidence:
every number must be a cell of a re-run query, every label must be allowed for its item,
every quote must occur in the source record.
"""
from __future__ import annotations

import re

from .core import Ctx, HarnessError, as_list, data_tables, finding, load_result_items, read_jsonl, select
from .risk import sanitize

MAX_RECORDS = 30
DATE_COLUMN = re.compile(r"date|month|week|valid|_from$|_to$", re.IGNORECASE)


def norm_key(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_")


def _q(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


# ---------------------------------------------------------------- profile

def profile(ctx: Ctx) -> list[dict]:
    db, cfg, out = ctx.db, ctx.config.get("profile") or {}, []
    for table in data_tables(db):
        cols = [r[0] for r in db.execute(f"DESCRIBE raw.{table}").fetchall()]
        first = _q(cols[0])
        total = db.execute(f"SELECT COUNT(*) FROM raw.{table}").fetchone()[0]

        # exact duplicate rows
        dups = db.execute(f"SELECT {first}, _n FROM (SELECT *, COUNT(*) AS _n FROM raw.{table} "
                          f"GROUP BY ALL HAVING COUNT(*) > 1) ORDER BY 1").fetchall()
        if dups:
            extra = sum(n - 1 for _, n in dups)
            out.append(finding(3, "duplicate", "high", table,
                               f"{extra} exact duplicate row(s) (of {total}). Counting them twice inflates every sum.",
                               records=[str(i) for i, _ in dups][:MAX_RECORDS], count=extra,
                               evidence=f"SELECT *, COUNT(*) FROM {table} GROUP BY ALL HAVING COUNT(*) > 1"))

        # the same key with different content (master data conflicts, re-issued records)
        key = (cfg.get("keys") or {}).get(table) or (cols[0] if cols[0].lower().endswith(("_id", "_ref")) else None)
        if key:
            rows = db.execute(f"SELECT {_q(key)} FROM (SELECT DISTINCT * FROM raw.{table}) "
                              f"GROUP BY 1 HAVING COUNT(*) > 1 ORDER BY 1").fetchall()
            if rows:
                out.append(finding(3, "duplicate_key", "high", f"{table}.{key}",
                                   f"{len(rows)} key value(s) occur more than once with different content. "
                                   "A join on this key multiplies rows.",
                                   records=[str(r[0]) for r in rows][:MAX_RECORDS], count=len(rows),
                                   evidence=f"SELECT * FROM {table} WHERE {key} IN (SELECT {key} FROM {table} GROUP BY 1 HAVING COUNT(*) > 1)"))

        for col in cols:
            c = _q(col)
            # missing values
            missing = db.execute(f"SELECT COUNT(*) FROM raw.{table} WHERE {c} IS NULL OR TRIM({c}) = ''").fetchone()[0]
            if missing:
                share = missing / total
                recs = [] if share > 0.5 else [str(r[0]) for r in db.execute(
                    f"SELECT {first} FROM raw.{table} WHERE {c} IS NULL OR TRIM({c}) = '' ORDER BY 1 LIMIT {MAX_RECORDS}").fetchall()]
                out.append(finding(3, "missing_value", "low" if share > 0.5 else "medium", f"{table}.{col}",
                                   f"{missing} of {total} rows have no value" + (" (mostly empty, probably optional)." if share > 0.5 else "."),
                                   records=recs, count=missing,
                                   evidence=f"SELECT COUNT(*) FROM {table} WHERE {col} IS NULL"))
            # mixed date formats
            if DATE_COLUMN.search(col):
                shapes = db.execute(f"SELECT regexp_replace({c}, '[0-9]', '9', 'g') AS shape, COUNT(*) FROM raw.{table} "
                                    f"WHERE {c} IS NOT NULL GROUP BY 1 ORDER BY 2 DESC").fetchall()
                if len(shapes) > 1:
                    minority = sum(n for _, n in shapes[1:])
                    desc = ", ".join(f"'{s}' x {n}" for s, n in shapes)
                    out.append(finding(3, "date_format", "medium", f"{table}.{col}",
                                       f"Mixed formats: {desc}. {minority} row(s) differ from the main format and "
                                       "are lost or misread by a naive date parse.", count=minority,
                                       evidence=f"SELECT regexp_replace(CAST({col} AS VARCHAR), '[0-9]', '9', 'g') AS shape, COUNT(*) FROM {table} GROUP BY 1"))
                    continue
            # spelling variants of the same value
            values = db.execute(f"SELECT {c}, COUNT(*) FROM raw.{table} WHERE {c} IS NOT NULL GROUP BY 1").fetchall()
            if 1 < len(values) <= 60 and not all(re.fullmatch(r"-?[\d.,]+", v) for v, _ in values):
                groups: dict[str, list] = {}
                for value, n in values:
                    groups.setdefault(re.sub(r"[^a-z0-9]", "", value.lower()), []).append((value, n))
                variants = {k: sorted(v, key=lambda x: -x[1]) for k, v in groups.items() if k and len(v) > 1}
                if variants:
                    affected = sum(n for v in variants.values() for _, n in v[1:])
                    desc = "; ".join(" / ".join(f"'{val}' x {n}" for val, n in v) for v in variants.values())
                    out.append(finding(3, "spelling_variant", "medium", f"{table}.{col}",
                                       f"{len(variants)} value(s) are written in several ways ({affected} rows off the main spelling): {desc}. "
                                       "A filter or GROUP BY on the raw value splits them.", count=affected,
                                       evidence=f"SELECT {col}, COUNT(*) FROM {table} GROUP BY 1 ORDER BY 1"))

    # records that point to nothing (config: relations)
    for rel in cfg.get("relations", []):
        (ft, fc), (tt, tc) = rel["from"].split("."), rel["to"].split(".")
        sql = (f"SELECT * FROM {ft} WHERE {fc} IS NOT NULL AND {fc} NOT IN (SELECT {tc} FROM {tt} WHERE {tc} IS NOT NULL)")
        cols, rows = select(db, sql)
        if rows:
            out.append(finding(3, "orphan", "high", f"{ft}.{fc}",
                               f"{len(rows)} row(s) reference a {tt}.{tc} that does not exist.",
                               records=[str(r[0]) for r in rows][:MAX_RECORDS], count=len(rows), evidence=sql))

    # conflicting definitions (config: conflicts)
    for con in cfg.get("conflicts", []):
        t, g, i, v = con["table"], con["group_by"], con["id"], con["value"]
        sql = f"SELECT {g}, {i}, {v} FROM {t} WHERE {g} IN (SELECT {g} FROM {t} GROUP BY 1 HAVING COUNT(DISTINCT {v}) > 1) ORDER BY 1, 2"
        groups = {}
        for term, rid, value in select(db, sql)[1]:
            groups.setdefault(term, []).append((str(rid), sanitize(str(value))[0]))
        for term, defs in groups.items():
            out.append(finding(3, "conflict", "high", f"{t}: {', '.join(d[0] for d in defs)}",
                               f"{len(defs)} conflicting entries for '{term}': " + " | ".join(f"{rid}: {val}" for rid, val in defs),
                               knowledge_key=f"{ctx.usecase}.{norm_key(term)}.{con.get('aspect', 'definition')}",
                               options=[f"{rid}: {val}" for rid, val in defs],
                               evidence=f"SELECT * FROM {t} WHERE {g} = '{term}'"))

    # custom checks (config: checks), each a query that returns the offending rows
    for chk in cfg.get("checks", []):
        cols, rows = select(db, chk["sql"])
        if rows:
            out.append(finding(chk.get("problem", 3), chk["type"], chk.get("severity", "medium"),
                               chk.get("where", chk["id"]), chk["what"].format(n=len(rows)),
                               knowledge_key=chk.get("knowledge_key"), options=chk.get("options"),
                               records=sorted({str(r[0]) for r in rows})[:MAX_RECORDS], count=len(rows),
                               evidence=" ".join(chk["sql"].split()), check_id=chk["id"]))
    return out


# ---------------------------------------------------------------- check

def _same(value, cell) -> bool:
    try:
        return abs(float(value) - float(cell)) <= 0.005 + 1e-9 * abs(float(value))
    except (TypeError, ValueError):
        return str(value).strip().lower() == str(cell).strip().lower()


def check(ctx: Ctx) -> list[dict]:
    out = []

    def add(type_, where, what, item=None, task=None, severity="high"):
        out.append(finding(3, type_, severity, where, what, phase="check", item=item, task=task))

    items = load_result_items(ctx.run_dir)
    evidence = {e["id"]: e for e in read_jsonl(ctx.run_dir / "evidence.jsonl")}
    profile_findings = {f["id"]: f for f in ctx_findings(ctx) if f.get("phase") == "profile"}
    reruns: dict[str, list | None] = {}

    def rerun(eid: str):
        """Re-run an evidence query. Returns its rows, or None if the result changed."""
        if eid not in reruns:
            from .core import result_hash
            try:
                cols, rows = select(ctx.db, evidence[eid]["sql"])
                reruns[eid] = rows if result_hash(cols, rows) == evidence[eid]["result_hash"] else None
            except HarnessError:
                reruns[eid] = None
        return reruns[eid]

    for task_id, tcfg in (ctx.config.get("tasks") or {}).items():
        tcfg = tcfg or {}
        free = bool(tcfg.get("free_items"))       # a request: the agent decides how many items answer it
        expected = [] if free else [e["id"] for e in ctx.items(task_id)]
        got = {str(i["id"]): i for i in items if str(i.get("task")) == task_id}
        missing = [e for e in expected if e not in got]
        if free and not got:
            add("missing_item", f"result: task {task_id}", "The request has no result item.", task=task_id)
        if missing:
            add("missing_item", f"result: task {task_id}",
                f"{len(missing)} of {len(expected)} expected item(s) have no result: {', '.join(missing[:20])}"
                + (" ..." if len(missing) > 20 else ""), task=task_id)
        allowed = None
        if tcfg.get("allowed_labels_sql"):
            allowed = {(str(a), str(b)) for a, b in select(ctx.db, tcfg["allowed_labels_sql"])[1]}
        sources = None
        if tcfg.get("quote_source_sql"):
            sources = {str(a): " ".join(sanitize(str(b or ""))[0].lower().split())
                       for a, b in select(ctx.db, tcfg["quote_source_sql"])[1]}

        for item_id, item in got.items():
            where = f"result: item {item_id}"
            if not free and item_id not in expected:
                add("unknown_item", where, f"Not an expected item of task {task_id}.", item_id, task_id)
                continue
            empty = [f for f in tcfg.get("required_fields", []) if item.get(f) in (None, "", [], {})]
            if empty:
                add("missing_field", where, f"Required field(s) empty: {', '.join(empty)}.", item_id, task_id)
            cells = []
            for eid in as_list(item.get("evidence")):
                if eid not in evidence:
                    add("missing_evidence", where, f"Cites {eid}, which is not in the evidence log.", item_id, task_id)
                elif (rows := rerun(eid)) is None:
                    add("evidence_mismatch", where, f"Re-running {eid} gives a different result than logged.", item_id, task_id)
                else:
                    cells += [c for row in rows for c in row]
            if tcfg.get("verify_value") and item.get("value") not in (None, ""):
                if not any(_same(item["value"], c) for c in cells if c is not None):
                    add("value_not_in_evidence", where,
                        f"Value {item['value']!r} is not a cell of the cited evidence. The number is not confirmed by SQL.",
                        item_id, task_id)
            if allowed is not None:
                bad = [l for l in as_list(item.get("labels")) if (item_id, str(l)) not in allowed]
                if bad:
                    add("invalid_label", where, f"Label(s) not allowed for this item: {', '.join(map(str, bad))}.", item_id, task_id)
            if sources is not None:
                for quote in as_list(item.get("quote")):
                    if " ".join(str(quote).lower().split()) not in sources.get(item_id, ""):
                        add("quote_not_found", where, "Quoted evidence does not occur in the source record.", item_id, task_id)
            want = set(tcfg.get("cover_finding_types", []))
            if want:
                cited = {profile_findings[f]["type"] for f in as_list(item.get("findings")) if f in profile_findings}
                present = {f["type"] for f in profile_findings.values()} & want
                if present - cited:
                    add("finding_not_covered", where,
                        f"Detected trap type(s) not referenced in 'findings': {', '.join(sorted(present - cited))}.",
                        item_id, task_id, severity="medium")
    known_tasks = set(ctx.config.get("tasks") or {})
    for item in items:
        if str(item.get("task")) not in known_tasks:
            out.append(finding(1, "out_of_scope", "high", f"result: item {item['id']}",
                               f"Task '{item.get('task')}' is not part of the mission.", phase="check", item=str(item["id"])))
    return out


def ctx_findings(ctx: Ctx) -> list[dict]:
    from .core import load_findings
    return load_findings(ctx.run_dir)
