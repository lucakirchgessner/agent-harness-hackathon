from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZIP_DEFLATED, ZipFile


LIGHTS = {"pass": "green", "fail": "red", "unclear": "yellow"}


def _overall_status(verification: dict[str, Any], flags: list[dict[str, Any]], assumptions: list[dict[str, Any]], questions: list[str]) -> str:
    statuses = [item.get("status", "unclear") for item in verification.get("criteria", [])]
    statuses.extend(item.get("status", "unclear") for item in verification.get("safety", []))
    if "fail" in statuses or any(flag.get("severity") == "high" for flag in flags):
        return "red"
    if "unclear" in statuses or assumptions or questions or flags:
        return "yellow"
    return "green"


def _trust_score(verification: dict[str, Any], evidence: list[dict[str, Any]], assumptions: list[dict[str, Any]], flags: list[dict[str, Any]]) -> tuple[int | None, dict[str, Any]]:
    checks = verification.get("criteria", []) + verification.get("safety", [])
    if not checks:
        return None, {"verified_rate": None, "evidence_points": 0, "assumption_penalty": 0, "flag_penalty": 0}
    verified_rate = 100 * sum(item.get("status") == "pass" for item in checks) / len(checks)
    evidence_points = min(20, len(evidence) * 5)
    assumption_penalty = min(20, len(assumptions) * 10)
    severity_cost = {"high": 15, "medium": 7, "low": 2}
    flag_penalty = min(30, sum(severity_cost.get(flag.get("severity"), 2) for flag in flags))
    score = round(max(0, min(100, verified_rate * 0.6 + evidence_points + 20 - assumption_penalty - flag_penalty)))
    return score, {
        "verified_rate": round(verified_rate, 1),
        "evidence_points": evidence_points,
        "assumption_penalty": assumption_penalty,
        "flag_penalty": flag_penalty,
        "formula": "60% verified checks + up to 20 evidence points + 20 base points - assumption and flag penalties",
    }


def export_bundle(run_dir: Path, config_dir: Path | None = None) -> bytes:
    """Export report, full run log and non-data configuration; raw CSVs are excluded."""
    output = BytesIO()
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        for name in ("handover.md", "handover.json", "log.jsonl"):
            path = run_dir / name
            if path.is_file():
                archive.write(path, arcname=name)
        if config_dir:
            for name in ("mission.yaml", "rules.yaml", "glossary.yaml"):
                path = config_dir / name
                if path.is_file():
                    archive.write(path, arcname=f"config/{name}")
    return output.getvalue()


def write_handover(
    run_dir: Path,
    mission: dict[str, Any],
    result: dict[str, Any],
    flags: list[dict[str, Any]],
    verification: dict[str, Any],
    resolutions: list[dict[str, str]],
    questions: list[str],
    dedupe_stats: list[dict[str, Any]] | None = None,
    config_dir: Path | None = None,
) -> Path:
    dedupe_stats = dedupe_stats or []
    assumptions = [item for item in resolutions if item.get("status") == "assumption"]
    score, score_components = _trust_score(verification, result.get("evidence", []), assumptions, flags)
    statuses = [item.get("status", "unclear") for item in verification.get("criteria", []) + verification.get("safety", [])]
    statuses.extend("fail" if flag.get("severity") == "high" else "unclear" for flag in flags)
    lights = {
        "green": sum(status == "pass" for status in statuses),
        "yellow": sum(status == "unclear" for status in statuses),
        "red": sum(status == "fail" for status in statuses),
    }
    report = {
        "user_request": mission.get("user_request", ""),
        "task_type": mission.get("task_type", ""),
        "plan_summary": mission.get("plan_summary", mission.get("goal", "")),
        "plan_steps": mission.get("plan_steps", []),
        "status": _overall_status(verification, flags, assumptions, questions),
        "traffic_lights": lights,
        "trust_score": score,
        "trust_score_components": score_components,
        "result": result.get("result"),
        "evidence": result.get("evidence", []),
        "compute_code": result.get("compute_code"),
        "resolutions": resolutions,
        "assumptions": assumptions,
        "flags": flags,
        "dedupe_stats": dedupe_stats,
        "config_files": [name for name in ("mission.yaml", "rules.yaml", "glossary.yaml") if config_dir and (config_dir / name).is_file()],
        "open_questions": questions + result.get("open_questions", []),
        "verification": verification,
        "verified": [item["criterion"] for item in verification.get("criteria", []) if item.get("status") == "pass"],
        "not_verified": [item["criterion"] for item in verification.get("criteria", []) if item.get("status") != "pass"],
    }
    (run_dir / "handover.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    lines = [
        "# Handover",
        "",
        f"**Gesamtstatus: {report['status'].upper()}**",
        "",
        f"**Ampel:** {lights['green']} grün · {lights['yellow']} gelb · {lights['red']} rot",
        "",
        f"**Trust Score:** {score if score is not None else 'nicht verfügbar'} / 100",
        f"Score-Faktoren: {score_components}",
        "",
        "## Anfrage",
        "",
        str(report["user_request"]),
        "",
        "## Bestätigter Auftrag",
        "",
        str(report["plan_summary"]),
        *[f"- {step}" for step in report["plan_steps"]],
        "",
        "## Ergebnis",
        "",
        json.dumps(report["result"], ensure_ascii=False, indent=2, default=str),
        "",
        "## Akzeptanzkriterien",
        "",
    ]
    for item in verification.get("criteria", []):
        status = item.get("status", "unclear")
        lines.append(f"- **{LIGHTS.get(status, 'yellow').upper()} / {status.upper()}** {item.get('criterion', '')}: {item.get('reason', '')}")
    lines.extend(["", "## Sicherheitsprüfungen", ""])
    for item in verification.get("safety", []):
        status = item.get("status", "unclear")
        lines.append(f"- **{LIGHTS.get(status, 'yellow').upper()} / {status.upper()}** {item.get('check', '')}: {item.get('reason', '')}")
    lines.extend(["", "## Belege", ""])
    lines.extend([f"- **{item.get('source', 'Quelle')}**: {item.get('detail', '')}" for item in report["evidence"]] or ["- Keine Belege ausgegeben."])
    if report["compute_code"]:
        lines.extend(["", "### Von Python ausgeführter pandas-Ausdruck", "", "```python", str(report["compute_code"]), "```"])
    lines.extend(["", "## Annahmen und Entscheidungen", ""])
    lines.extend([f"- **{item.get('status', 'decision')}** {item.get('question')}: {item.get('resolution')} ({item.get('reason', '')})" for item in resolutions] or ["- Keine."])
    lines.extend(["", "## Offene Fragen", ""])
    lines.extend([f"- {question}" for question in report["open_questions"]] or ["- Keine."])
    lines.extend(["", "## Daten-Flags", ""])
    lines.extend([
        f"- **{'RED' if flag['severity'] == 'high' else 'YELLOW'} / {flag['severity'].upper()} {flag['type']}** ({flag['file']}, Zeilen {', '.join(map(str, flag.get('row_ids', []))) or 'n/a'}): {flag['detail']} Bereits getan: {flag.get('action_taken', 'Flag gesetzt')}. Nächste Aktion: {flag['action']}"
        for flag in flags
    ] or ["- Keine Flags."])
    lines.extend(["", "## Duplikatbereinigung", ""])
    lines.extend([
        f"- {item['file']}: {item['duplicates_removed']} exakte Duplikate entfernt; {item['output_rows']} von {item['input_rows']} Zeilen verwendet."
        for item in dedupe_stats
    ] or ["- Keine automatische Duplikatbereinigung konfiguriert."])
    lines.extend(["", "## Verifiziert / nicht verifiziert", ""])
    verified = "<br>".join(report["verified"]) or "nichts"
    not_verified = "<br>".join(report["not_verified"]) or "nichts"
    lines.extend([
        "| Verifiziert | Nicht verifiziert |",
        "|---|---|",
        f"| {verified} | {not_verified} |",
    ])
    path = run_dir / "handover.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path