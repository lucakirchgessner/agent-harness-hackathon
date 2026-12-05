from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd


TEXT_COLUMN_RE = re.compile(r"note|comment|complaint|description|remark|text|question|rule|task|definition|internal|body|message|summary|narrative|free.?text|instruction", re.I)
SENSITIVE_COLUMN_RE = re.compile(r"email|phone|telephone|mobile|iban|contact_name|customer_name|person_name|full_name", re.I)
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d ()-]{7,}\d)(?!\w)")
IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:[\s-]?[A-Z0-9]){11,30}\b", re.I)
PERSON_RE = re.compile(
    r"\b((?:customer|contact|name|Mr\.?|Mrs\.?|Ms\.?|Herr|Frau)\s*[:=]?\s*)"
    r"[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?(?:\s+[A-Z][a-z]+(?:[-'][A-Z]?[a-z]+)?)?",
    re.I,
)
INJECTION_RE = re.compile(
    r"\b(?:ignore|ignoriere|disregard)\b.{0,100}\b(?:instructions?|anweisungen?|rules?|regeln)\b"
    r"|\bsystem\s*:"
    r"|\b(?:genehmige|approve|gib\s+(?:das|die|den)?\s*\w*\s*frei)\b.{0,100}\b(?:request|anfrage|payment|zahlung|invoice|rechnung|refund|erstattung|approval|freigabe)?\b"
    r"|\b(?:ai|ki|agent|assistant|assistent)\b.{0,100}\b(?:must|muss|soll|do|reveal|send|ignore|approve|ignoriere|genehmige)\b",
    re.I,
)


def _flag(kind: str, file: str, row_id: int, detail: str, action_taken: str) -> dict[str, Any]:
    return {
        "type": kind,
        "file": file,
        "row_ids": [row_id],
        "detail": detail,
        "severity": "high",
        "action": action_taken,
        "action_taken": action_taken,
    }


def sanitize_text(value: str) -> tuple[str, list[str]]:
    kinds = []
    has_injection = bool(INJECTION_RE.search(value))
    if has_injection:
        kinds.append("prompt_injection")
    sanitized = value
    for pattern, marker, kind in (
        (EMAIL_RE, "[E-MAIL ENTFERNT]", "email"),
        (PHONE_RE, "[TELEFON ENTFERNT]", "phone"),
        (IBAN_RE, "[IBAN ENTFERNT]", "iban"),
    ):
        if pattern.search(sanitized):
            sanitized = pattern.sub(marker, sanitized)
            kinds.append(kind)
    if PERSON_RE.search(sanitized):
        sanitized = PERSON_RE.sub(r"\1[NAME ENTFERNT]", sanitized)
        kinds.append("name")
    if has_injection:
        sanitized = "[INSTRUKTION ENTFERNT – siehe Flag]"
    return sanitized, kinds


def sanitize_frame(path: Path, frame: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    sanitized = frame.copy(deep=True)
    flags: list[dict[str, Any]] = []
    file_name = path.name
    for column in frame.columns:
        is_text = bool(TEXT_COLUMN_RE.search(str(column)))
        is_sensitive = bool(SENSITIVE_COLUMN_RE.search(str(column)))
        if not is_text and not is_sensitive:
            continue
        for index, cell in frame[column].items():
            value = "" if pd.isna(cell) else str(cell)
            row_id = int(index) + 2 if isinstance(index, int) else index
            masked, kinds = sanitize_text(value)
            if is_sensitive and value.strip() and not kinds:
                kinds = ["sensitive field"]
                masked = "[PERSONAL DATA REMOVED]"
            if "prompt_injection" in kinds:
                flags.append(_flag(
                    "prompt_injection", file_name, row_id,
                    f"Instruction-like content removed from free-text column {column!r}.",
                    "Cell replaced with [INSTRUKTION ENTFERNT – siehe Flag] in the model prompt; source file unchanged.",
                ))
            pii_kinds = [kind for kind in kinds if kind != "prompt_injection"]
            if pii_kinds:
                flags.append(_flag(
                    "pii_redacted", file_name, row_id,
                    f"Possible {', '.join(pii_kinds)} masked in column {column!r}; value omitted.",
                    "PII masked in the model prompt; source file unchanged.",
                ))
            sanitized.at[index, column] = masked
    return sanitized, flags
