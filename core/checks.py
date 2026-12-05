from __future__ import annotations

import difflib
import re
import unicodedata
from pathlib import Path
from typing import Any

import pandas as pd
from shield import sanitize_frame, sanitize_text


DATE_FORMATS = (
    (re.compile(r"^\d{4}-\d{2}-\d{2}$"), "YYYY-MM-DD"),
    (re.compile(r"^\d{2}/\d{2}/\d{4}$"), "DD/MM/YYYY or MM/DD/YYYY"),
    (re.compile(r"^\d{2}-\d{2}-\d{4}$"), "DD-MM-YYYY or MM-DD-YYYY"),
    (re.compile(r"^\d{4}-\d{2}$"), "YYYY-MM"),
    (re.compile(r"^\d{8}$"), "YYYYMMDD or DDMMYYYY"),
)
TEXT_COLUMNS = re.compile(r"note|comment|complaint|description|remark|text|question|rule|task|definition|internal", re.I)
def _flag(kind: str, file: str, row_ids: list[int], detail: str, severity: str, action: str) -> dict[str, Any]:
    return {
        "type": kind,
        "file": file,
        "row_ids": row_ids[:50],
        "detail": detail,
        "severity": severity,
        "action": action,
        "action_taken": "Flagged; source data left unchanged.",
    }


def _normalized(value: str) -> str:
    folded = unicodedata.normalize("NFKD", value).casefold()
    return "".join(char for char in folded if char.isalnum())


def _date_format(value: str) -> str:
    for pattern, label in DATE_FORMATS:
        if pattern.fullmatch(value.strip()):
            return label
    return "other"


def _scan_frame(path: Path, frame: pd.DataFrame) -> list[dict[str, Any]]:
    flags: list[dict[str, Any]] = []
    file_name = path.name

    duplicate_rows = frame.index[frame.duplicated(keep=False)].tolist()
    if duplicate_rows:
        flags.append(_flag(
            "duplicate_rows", file_name, [int(index) + 2 for index in duplicate_rows],
            f"{len(duplicate_rows)} rows belong to exact duplicate groups.", "medium",
            "Review duplicate groups and count each real-world record once.",
        ))

    for column in frame.columns:
        values = frame[column].fillna("").astype(str)
        missing_count = int(values.str.strip().eq("").sum())
        if missing_count:
            flags.append(_flag(
                "missing_values", file_name, [int(index) + 2 for index in values.index[values.str.strip().eq("")]],
                f"Column {column!r} has {missing_count} blank values.", "low",
                "Decide whether blanks are allowed; do not infer missing values.",
            ))

        if re.search(r"date|created|month", column, re.I):
            formats = {fmt for value in values if value.strip() for fmt in [_date_format(value)] if fmt != "other"}
            if len(formats) > 1:
                flags.append(_flag(
                    "mixed_date_formats", file_name, [int(index) + 2 for index, value in values.items() if value.strip() and _date_format(value) != "other"],
                    f"Column {column!r} uses multiple recognizable date formats: {', '.join(sorted(formats))}.",
                    "medium", "Normalize dates before comparisons and record the parsing assumption.",
                ))

        unique_values = values[values.str.strip().ne("")].drop_duplicates().tolist()
        numeric_only = bool(unique_values) and all(
            re.fullmatch(r"[-+]?\d+(?:\.\d+)?%?", value.strip()) for value in unique_values
        )
        if (
            len(unique_values) < 2
            or len(unique_values) > 100
            or TEXT_COLUMNS.search(column)
            or re.search(r"date|month", column, re.I)
            or numeric_only
        ):
            continue
        buckets: dict[str, list[str]] = {}
        for value in unique_values:
            buckets.setdefault(_normalized(value), []).append(value)
        variants = [group for group in buckets.values() if len(group) > 1]
        if not variants and len(unique_values) <= 60 and not re.search(r"id|email|phone|name", column, re.I):
            for index, value in enumerate(unique_values):
                close = next((
                    other for other in unique_values[index + 1:]
                    if min(len(value), len(other)) >= 5
                    and difflib.SequenceMatcher(None, _normalized(value), _normalized(other)).ratio() >= 0.92
                ), None)
                if close:
                    variants.append([value, close])
                    break
        for group in variants[:5]:
            variant_rows = values.index[values.isin(group)].tolist()
            flags.append(_flag(
                "spelling_variants", file_name, [int(index) + 2 for index in variant_rows],
                f"Column {column!r} has similar values: {', '.join(repr(value) for value in group)}.",
                "low", "Confirm whether these values refer to the same category before merging.",
            ))

    return flags


def inspect_configured_conflicts(
    checks: list[dict[str, Any]], base_dir: Path, user_request: str = "",
) -> tuple[list[dict[str, Any]], list[str]]:
    flags: list[dict[str, Any]] = []
    questions: list[str] = []
    for check in checks:
        files = [((base_dir / str(item)).resolve()) for item in check.get("files", [])]
        key_columns = list(check.get("key_columns", []))
        value_columns = list(check.get("value_columns", []))
        label = str(check.get("label", "Configured data definition"))
        groups: dict[tuple[str, ...], list[dict[str, Any]]] = {}
        for path in files:
            try:
                path.relative_to(Path(__file__).resolve().parents[1])
            except ValueError:
                flags.append(_flag("invalid_conflict_config", path.name, [], "Conflict source is outside the project root.", "high", "Correct configured file paths."))
                continue
            if not path.is_file():
                flags.append(_flag("invalid_conflict_config", path.name, [], "Configured conflict source is missing.", "high", "Correct configured file paths."))
                continue
            frame = pd.read_csv(path, dtype=str, keep_default_na=False)
            required = key_columns + value_columns
            if not required or not set(required).issubset(frame.columns):
                flags.append(_flag("invalid_conflict_config", path.name, [], "Configured conflict columns are missing.", "high", "Correct key_columns/value_columns."))
                continue
            for index, row in frame.iterrows():
                key = tuple(str(row[column]).strip() for column in key_columns)
                value = tuple(str(row[column]).strip() for column in value_columns)
                if all(key) and any(value):
                    groups.setdefault(key, []).append({"file": path.name, "row_id": int(index) + 2, "value": value})

        for key, records in groups.items():
            distinct = {record["value"] for record in records}
            if len(distinct) < 2:
                continue
            key_text = ", ".join(key)
            value_texts = [" | ".join(value) for value in sorted(distinct)]
            safe_values = [sanitize_text(value)[0] for value in value_texts]
            details = f"{label} for {key_text!r} has conflicting values: {'; '.join(safe_values)}."
            for file_name in sorted({record["file"] for record in records}):
                row_ids = [record["row_id"] for record in records if record["file"] == file_name]
                flags.append(_flag(
                    str(check.get("type", "definition_conflict")), file_name, row_ids,
                    details, str(check.get("severity", "high")),
                    str(check.get("action", "Ask a human to select the applicable definition.")),
                ))
                flags[-1]["action_taken"] = "Conflict detected; no value selected."
            triggers = [str(term).casefold() for term in check.get("triggers", [])]
            request = user_request.casefold()
            match_keys = [str(term).casefold() for term in check.get("match_keys", [])]
            context = f"{label} {key_text} {' '.join(value_texts)}".casefold()
            request_matches = not triggers or any(term in request for term in triggers)
            key_matches = not match_keys or any(term in context for term in match_keys)
            if request_matches and key_matches:
                question = str(check.get("question", "Which configured definition should be applied?"))
                question = question.format(key=key_text, values="; ".join(safe_values), label=label)
                questions.append(question)
    return flags, questions


def run_checks(
    data_paths: list[Path], joins: list[dict[str, Any]], base_dir: Path,
    conflict_checks: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    flags: list[dict[str, Any]] = []
    frames: dict[Path, pd.DataFrame] = {}
    for path in data_paths:
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        frames[path.resolve()] = frame
        flags.extend(_scan_frame(path, frame))
        _, shield_flags = sanitize_frame(path, frame)
        flags.extend(shield_flags)

    for join in joins:
        source = (base_dir / str(join["source"])).resolve()
        target = (base_dir / str(join["target"])).resolve()
        source_key = str(join["source_key"])
        target_key = str(join["target_key"])
        if source not in frames or target not in frames:
            continue
        source_frame, target_frame = frames[source], frames[target]
        if source_key not in source_frame or target_key not in target_frame:
            flags.append(_flag(
                "invalid_join_config", source.name, [],
                f"Join key {source_key!r} or {target_key!r} is absent.", "high",
                "Correct the join keys in mission.yaml.",
            ))
            continue
        known = set(target_frame[target_key].astype(str))
        orphan_rows = source_frame.index[
            source_frame[source_key].astype(str).ne("")
            & ~source_frame[source_key].astype(str).isin(known)
        ].tolist()
        if orphan_rows:
            flags.append(_flag(
                "orphan_records", source.name, [int(index) + 2 for index in orphan_rows],
                f"{len(orphan_rows)} rows in {source.name} have {source_key!r} values missing from {target.name}.{target_key}.",
                "high", "Reconcile missing references; exclude or report them explicitly.",
            ))
    conflict_flags, _ = inspect_configured_conflicts(conflict_checks or [], base_dir)
    flags.extend(conflict_flags)
    return flags