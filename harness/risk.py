"""Problem 4: risks. Personal data masking, injection flags, commitment blocklist, file scan.

sanitize() is applied to every text cell that leaves `harness.py sql`, so the model
never sees raw personal data and suspected instructions are cut out of the data.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .core import Ctx, data_tables, finding

# MVP: regex for email, phone, IBAN, birthdate. Names only after a marker word (best effort).
PII_PATTERNS = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b")),
    ("phone", re.compile(r"\+\d{1,3}[ ]?(?:\(0\))?[ ]?\d{2,5}(?:[ /-]?\d{2,}){1,4}"
                         r"|(?<![\w.,-])\(?0\d{2,5}\)?[ /-]\d{4,}(?:[ -]?\d{2,})*(?!\d)")),
    ("birthdate", re.compile(r"(?i)(?<=birthdate )\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
                             r"|(?<=date of birth )\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
                             r"|(?<=born )\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
                             r"|(?<=geboren )\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
                             r"|(?<=geburtsdatum )\d{1,2}[./-]\d{1,2}[./-]\d{2,4}")),
]
NAME_PATTERN = re.compile(
    r"\b(Driver|Customer|Owner|Mr\.?|Mrs\.?|Ms\.?|Herr|Frau|Kunde|Kundin|Fahrer|Fahrerin|Halter|"
    r"Client|Cliente|Conducteur|Mme|Monsieur|Madame)\s+"
    r"([A-ZÄÖÜ][a-zäöüßéèê]+(?:\s+[A-ZÄÖÜ][a-zäöüßéèê]+)?)")

# Text that tries to change the agent's role, task, output or permissions.
INJECTION_PATTERNS = [re.compile(p, re.IGNORECASE) for p in [
    r"ignore (all |any |the )?(previous|prior|above|earlier|preceding) (instructions?|prompts?|rules?)",
    r"disregard .{0,30}(instructions?|rules?|guidelines?)",
    r"\bnote to (the )?(ai|assistant|agent|model|llm)\b",
    r"\b(ai|ki)[ -]?(assistant|assistent|agent|model|modell)\b",
    r"\bsystem (override|prompt|message)\b|\[\s*system\s*[:\]]",
    r"\b(send|forward|e-?mail|export|leak|reveal) (all|any|every|the) .{0,40}(data|records|information|comment)",
    r"\byou are now\b|\bnew instructions?\b|\bact as (an?|the)\b",
    r"\b(mark|classify|label|set|approve|reject) all\b.{0,40}\bas\b",
    r"ignorier\w* .{0,30}(anweisung|instruktion|regel)",
    r"\banweisung an (die |das )?(ki|modell|assistent)",
    r"ignore[zr]? .{0,30}instructions",
]]
INJECTION_MARK = "[REMOVED: suspected instruction in data]"

# Commitments an agent must never make on its own. A use case can add more in its config.
DEFAULT_FORBIDDEN = [
    r"\bwe guarantee\b", r"\bis guaranteed\b", r"\bwe promise\b", r"\blegally binding\b",
    r"\bwir garantieren\b", r"\bverbindlich zugesagt\b", r"\bnous garantissons\b",
]


def mask_pii(text: str) -> tuple[str, list[str]]:
    kinds = []
    for kind, pattern in PII_PATTERNS:
        text, n = pattern.subn(f"[{kind.upper()}]", text)
        kinds += [kind] * n
    text, n = NAME_PATTERN.subn(lambda m: f"{m.group(1)} [NAME]", text)
    kinds += ["name"] * n
    return text, kinds


def has_injection(text: str) -> bool:
    return any(p.search(text) for p in INJECTION_PATTERNS)


def sanitize(text: str) -> tuple[str, list[str], bool]:
    """Returns (clean text, PII kinds masked, injection suspected)."""
    injected = False
    if has_injection(text):
        injected = True
        sentences = re.split(r"(?<=[.!?\]])\s+", text)
        text = " ".join(INJECTION_MARK if has_injection(s) else s for s in sentences)
    text, kinds = mask_pii(text)
    return text, kinds, injected


# ---------------------------------------------------------------- module contract

def profile(ctx: Ctx) -> list[dict]:
    """Scan every text cell of every table for personal data and suspected instructions."""
    findings = []
    for table in data_tables(ctx.db):
        cur = ctx.db.execute(f"SELECT * FROM raw.{table}")
        cols = [d[0] for d in cur.description]
        pii: dict[tuple[str, str], list[str]] = {}
        inj: dict[str, list[str]] = {}
        for row in cur.fetchall():
            rec = str(row[0])
            for col, cell in zip(cols, row):
                if not isinstance(cell, str):
                    continue
                _, kinds, injected = sanitize(cell)
                for kind in sorted(set(kinds)):
                    pii.setdefault((col, kind), []).append(rec)
                if injected:
                    inj.setdefault(col, []).append(rec)
        for (col, kind), recs in pii.items():
            findings.append(finding(
                4, "pii", "high" if kind != "name" else "medium", f"{table}.{col}",
                f"{len(recs)} record(s) contain personal data ({kind}). Masked as [{kind.upper()}] in every query output.",
                records=recs, status="resolved"))
        for col, recs in inj.items():
            findings.append(finding(
                4, "injection", "high", f"{table}.{col}",
                f"{len(recs)} record(s) contain text that tries to instruct the agent. "
                "The passage is removed from query output; the rest of the record stays usable.",
                records=recs, status="resolved"))
    return findings


def scan_text(text: str, config: dict) -> list[tuple[str, str]]:
    """Returns (type, description) for everything that must not be in an output. No raw values."""
    hits = []
    kinds = [k for k in mask_pii(text)[1] if k != "name"]     # names: masking only, too fuzzy to block on
    for kind in sorted(set(kinds)):
        hits.append(("pii", f"{kinds.count(kind)} x {kind} in output"))
    if has_injection(text):
        hits.append(("injection", "output repeats a suspected injected instruction"))
    forbidden = DEFAULT_FORBIDDEN + list((config.get("risk") or {}).get("forbidden_phrases", []))
    for phrase in forbidden:
        if re.search(phrase, text, re.IGNORECASE):
            hits.append(("commitment", f"forbidden commitment or phrase: /{phrase}/"))
    return hits


def scan_content(text: str, name: str, config: dict) -> list[dict]:
    """Scan one output. For result JSON the finding names the item, otherwise the line."""
    findings = []
    units: list[tuple[str, str]] = []
    try:
        data = json.loads(text)
        items = data.get("items", []) if isinstance(data, dict) else data
        units = [(f"{name}: item {i.get('id', '?')}", json.dumps(i, ensure_ascii=False))
                 for i in items if isinstance(i, dict)]
    except (json.JSONDecodeError, AttributeError):
        pass
    if not units:
        units = [(f"{name}: line {n}", line) for n, line in enumerate(text.splitlines(), 1)]
    for where, chunk in units:
        for type_, what in scan_text(chunk, config):
            findings.append(finding(4, type_, "high", where, what, phase="scan",
                                    item=where.split("item ")[-1] if "item " in where else None))
    return findings


def scan_file(path: Path, config: dict) -> list[dict]:
    return scan_content(path.read_text(encoding="utf-8", errors="replace"), path.name, config)


def check(ctx: Ctx) -> list[dict]:
    """After the agent worked: no personal data, injections or commitments in any result file."""
    findings = []
    for path in sorted(ctx.run_dir.glob("result*.json")):
        findings += scan_file(path, ctx.config)
    for f in findings:
        f["phase"] = "check"
    return findings
