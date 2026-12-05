from __future__ import annotations

import hashlib
import html
import json
import sys
from pathlib import Path
from typing import Any

import streamlit as st


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "core"))

from pipeline import STEPS, run as run_pipeline  # noqa: E402
from uploads import create_upload_workspace  # noqa: E402
from handover import export_bundle  # noqa: E402


STEP_COPY = {
    1: ("Auftrag verstehen", "Wir übersetzen deine Frage in einen klaren Auftrag mit Ziel und Prüfkriterien.", "Damit die KI das richtige Problem löst."),
    2: ("Wissen holen", "Wir laden Regeln, Definitionen und frühere Entscheidungen.", "Damit nichts zweimal geklärt werden muss."),
    3: ("Unklares klären", "Wo es mehrere Deutungen gibt, fragen wir nach oder legen die Annahme offen.", "Raten ist verboten."),
    4: ("Daten prüfen", "Python entfernt exakte Duplikate und prüft Datenqualität; KI kann ähnliche Formulierungen vorschlagen.", "Gleiche Daten sollen nicht doppelt zählen."),
    5: ("Ausführen", "Die KI plant, Python rechnet.", "KI versteht, Code rechnet exakt."),
    6: ("Gegenprüfen", "Ein zweiter Prüfer checkt das Ergebnis gegen die Kriterien.", "Vier-Augen-Prinzip."),
    7: ("Übergeben", "Du bekommst Ergebnis, Belege, offene Punkte und was geprüft ist.", "Damit du Verantwortung übernehmen kannst."),
    8: ("Lernen", "Deine Klärungen werden gespeichert.", "Beim nächsten Mal weiß das System es schon."),
}
STEP_FEATURES = {
    1: "Plug-in Use Cases · Stop & Ask",
    2: "Shared Memory",
    3: "Stop & Ask · Shared Memory",
    4: "Data Shield · Trap Detector · Exact Compute",
    5: "Exact Compute · Shared Memory",
    6: "Quality Gate",
    7: "Trust Handover",
    8: "Shared Memory · Full Audit Trail",
}
FEATURES = [
    ("✓", "Quality Gate", "Stoppt Ergebnisse, die Kriterien nicht bestehen."),
    ("?", "Stop & Ask", "Fragt nach, wenn Definitionen oder Begriffe unklar sind."),
    ("⛨", "Data Shield", "Entfernt erkannte Anweisungen und maskiert persönliche Daten."),
    ("⌕", "Trap Detector", "Findet Lücken, Duplikate und widersprüchliche Daten."),
    ("Σ", "Exact Compute", "Python rechnet Zahlen statt die KI raten zu lassen."),
    ("↻", "Shared Memory", "Nutzt grüne, verifizierte Antworten bei identischen Daten erneut."),
    ("▮", "Trust Handover", "Zeigt Ampel, Belege, Flags und offene Fragen."),
    ("≋", "Full Audit Trail", "Protokolliert Ein- und Ausgabe, Modell und Dauer je Schritt."),
    ("↳", "Plug-in Use Cases", "Nimmt freie Fragen und CSVs ohne festen Fall-Selector an."),
]
def _badge(status: str, label: str | None = None) -> None:
    color = {"green": "green", "pass": "green", "red": "red", "fail": "red", "yellow": "yellow", "unclear": "yellow"}.get(status, "blue")
    st.markdown(f'<span class="badge badge-{color}">{html.escape(label or status.upper())}</span>', unsafe_allow_html=True)


def _signature(question: str, uploads: list[Any], semantic_dedupe: bool) -> str:
    digest = hashlib.sha256(question.encode("utf-8"))
    digest.update(str(semantic_dedupe).encode("ascii"))
    for upload in uploads:
        digest.update(upload.name.encode("utf-8"))
        digest.update(upload.getvalue())
    return digest.hexdigest()


def _step_output(state: dict[str, Any], step: int) -> Any:
    path = state.get("log_path")
    if not path or not Path(path).is_file():
        return None
    output = None
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        if record.get("step") == step:
            output = record.get("output")
    return output


def _verification_score(state: dict[str, Any]) -> tuple[int | None, int, int]:
    verification = state.get("verification", {})
    items = verification.get("criteria", []) + verification.get("safety", [])
    if not items:
        return None, 0, 0
    passed = sum(item.get("status") == "pass" for item in items)
    return round(100 * passed / len(items)), passed, len(items)


def _progress_callback(slot: Any):
    def update(record: dict[str, Any]) -> None:
        title = STEP_COPY.get(record["step"], (record["name"], "", ""))[0]
        features = STEP_FEATURES.get(record["step"], "")
        label = {"running": "läuft", "completed": "fertig", "failed": "fehlgeschlagen"}.get(record.get("status"), "läuft")
        progress = (record["step"] - 1 + (0.5 if label == "läuft" else 1)) / len(STEPS)
        slot.progress(progress, text=f"{record['step']}/8 · {title} · {label} · {features}")
    return update


def _render_step_detail(state: dict[str, Any], step: int) -> None:
    if step == 1:
        mission = state.get("mission", {})
        st.write(mission.get("plan_summary", mission.get("goal", "Auftrag wird erstellt.")))
        st.caption(f"Task-Typ: {mission.get('task_type', 'wird bestimmt')}")
    elif step == 2:
        st.write("Globale Regeln, Wissen und verifizierte Antworten geladen.")
    elif step == 3:
        for item in state.get("resolutions", []):
            st.write(f"{item['status']}: {item['question']} → {item['resolution']}")
        for question in state.get("questions", []):
            st.warning(f"Rückfrage: {question}")
    elif step == 4:
        for item in state.get("dedupe_stats", []):
            st.success(f"Python: {item['duplicates_removed']} exakte Duplikate aus {item['file']} entfernt ({item['input_rows']} → {item['output_rows']} Zeilen).")
        for flag in state.get("semantic_candidates", []):
            st.info(f"KI-Kandidat, noch nicht entfernt: {flag['file']} · Zeilen {flag['row_ids']} · {flag['detail']}")
        for flag in state.get("flags", []):
            st.caption(f"{flag['severity'].upper()} {flag['type']} · {flag['file']} · Zeilen {flag.get('row_ids', [])}: {flag['detail']} Bereits getan: {flag.get('action_taken', 'Flag gesetzt')}")
    elif step == 5:
        result = state.get("result", {})
        if result:
            st.write(result.get("result", ""))
            if result.get("compute_code"):
                st.code(result["compute_code"], language="python")
        else:
            st.write("Wartet auf Bestätigung.")
    elif step == 6 and state.get("verification"):
        for item in state["verification"].get("criteria", []) + state["verification"].get("safety", []):
            _badge(item.get("status", "unclear"), item.get("status", "unclear").upper())
            st.write(f"{item.get('criterion', item.get('check', 'Prüfung'))}: {item.get('reason', '')}")
    elif step == 7:
        st.write(str(state.get("handover_path", "Handover wird nach der Prüfung geschrieben.")))
    elif step == 8:
        st.write(f"{len(state.get('learned', {}).get('decisions', []))} Entscheidungen gespeichert.")


def _render_state(state: dict[str, Any], on_step: Any) -> None:
    status = "red" if state["status"] == "quality_failed" or any(flag.get("severity") == "high" for flag in state.get("flags", [])) else "yellow"
    if state["status"] == "completed" and status != "red" and all(item.get("status") == "pass" for item in state.get("verification", {}).get("criteria", [])):
        status = "green"
    _badge(status, state["status"].replace("_", " ").upper())

    if state["status"] == "needs_input":
        st.warning("Vor der Analyse ist etwas unklar. Bitte beantworte die Rückfragen.")
        answers = {}
        for index, question in enumerate(state["questions"]):
            answers[question] = st.text_input(question, key=f"answer_{state['run_id']}_{index}").strip()
        if st.button("Antworten und fortfahren", key=f"clarify_{state['run_id']}"):
            state = run_pipeline(state["usecase_dir"], state["user_request"], state=state, answers=answers, on_step=on_step)
            st.session_state["harness_run"] = state
            st.rerun()
        return

    if state["status"] == "needs_confirmation":
        st.markdown("### Was ich vorhabe")
        st.write(state["mission"]["plan_summary"])
        for action in state["mission"].get("plan_steps", []):
            st.caption(f"· {action}")
        for resolution in state.get("resolutions", []):
            st.info(f"{resolution['status']}: {resolution['resolution']}")
        for item in state.get("dedupe_stats", []):
            st.success(f"Python-Dedupe: {item['duplicates_removed']} exakte Dubletten aus {item['file']} entfernt ({item['input_rows']} → {item['output_rows']} Zeilen). Rohdatei bleibt erhalten.")
        for flag in state.get("flags", []):
            if flag.get("type") not in {"duplicate_rows_removed", "semantic_duplicate_candidate"}:
                st.warning(f"{flag['severity'].upper()} {flag['type']} · {flag['file']} Zeilen {flag.get('row_ids', [])}: {flag['detail']}")
        selections: dict[str, list[int]] = {}
        for index, candidate in enumerate(state.get("semantic_candidates", [])):
            label = f"Als Duplikat entfernen: {candidate['file']} · Zeilen {candidate['row_ids']} · {candidate['detail']}"
            if st.checkbox(label, key=f"drop_candidate_{state['run_id']}_{index}"):
                selections.setdefault(candidate["file"], []).extend(candidate["row_ids"])
        confirmed = st.checkbox("Auftrag, Datenhinweise und ausgewählte Duplikate bestätigen", key=f"confirm_{state['run_id']}")
        if st.button("Bestätigen und ausführen", disabled=not confirmed, key=f"execute_{state['run_id']}"):
            state = run_pipeline(
                state["usecase_dir"], state["user_request"], state=state, confirmed=True,
                confirmed_duplicates=selections, on_step=on_step,
            )
            st.session_state["harness_run"] = state
            st.rerun()
        return

    if state["status"] in {"completed", "quality_failed"}:
        if state.get("cache_notice"):
            st.success(state["cache_notice"])
        if state["status"] == "quality_failed":
            st.error("Quality Gate fehlgeschlagen. Das Ergebnis ist rot und nicht freigegeben.")
        st.markdown("### Ergebnis")
        st.write(state["result"].get("result"))
        handover_json = Path(state["handover_path"]).with_suffix(".json") if state.get("handover_path") else None
        report = json.loads(handover_json.read_text(encoding="utf-8")) if handover_json and handover_json.is_file() else {}
        trust_score = report.get("trust_score")
        if trust_score is not None:
            st.caption(f"Trust Score: {trust_score}/100 · {report.get('trust_score_components', {})}")
            st.progress(trust_score / 100)
        for evidence in state["result"].get("evidence", []):
            st.caption(f"Quelle: {evidence.get('source', '')} · {evidence.get('detail', '')}")
        if state.get("handover_path"):
            handover_path = Path(state["handover_path"])
            report = handover_path.read_text(encoding="utf-8")
            st.download_button("Handover herunterladen", report, file_name="handover.md", mime="text/markdown")
            bundle = export_bundle(state["run_dir"], state["usecase_dir"])
            st.download_button("Ausführlichen Audit-Report herunterladen", bundle, file_name=f"{state['run_id']}_audit.zip", mime="application/zip")


st.set_page_config(page_title="Agent Harness", page_icon="A", layout="wide", initial_sidebar_state="expanded")
st.markdown(f"<style>{(ROOT / 'frontend' / 'style.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
st.markdown('<div class="eyebrow">AGENT OPERATING LAYER</div>', unsafe_allow_html=True)
st.title("Agent Harness")
st.markdown('<div class="subtitle">Gleicher Kern. Jede Frage. Nachvollziehbare Ergebnisse.</div>', unsafe_allow_html=True)

with st.sidebar:
    page = st.radio("Ansicht", ["Analyse", "Ablauf"], horizontal=False)

if page == "Analyse":
    st.markdown("### Was der Harness für jede Anfrage tut")
    feature_rows = [FEATURES[index:index + 3] for index in range(0, len(FEATURES), 3)]
    for row in feature_rows:
        columns = st.columns(3, gap="small")
        for column, (icon, name, benefit) in zip(columns, row):
            with column:
                with st.container(border=True):
                    st.markdown(f"<div class='feature-icon'>{icon}</div><strong>{html.escape(name)}</strong>", unsafe_allow_html=True)
                    st.caption(benefit)
    st.markdown("## Frage und Datensatz")
    question = st.text_area("Deine Frage", placeholder="Was möchtest du über die Daten wissen?", key="free_question").strip()
    uploads = st.file_uploader("CSV-Dateien", type=["csv"], accept_multiple_files=True, key="free_dataset")
    semantic_dedupe = st.checkbox("KI zusätzlich nach ähnlich formulierten Duplikaten suchen lassen", value=False)
    if semantic_dedupe:
        st.caption("Die KI schlägt mögliche Dubletten vor. Entfernt werden sie erst, wenn du einzelne Vorschläge bestätigst.")
    st.caption("Exakte Duplikate entfernt der Harness mit Python vor der Analyse; Rohdateien bleiben erhalten.")
    signature = _signature(question, uploads or [], semantic_dedupe)
    live_progress = st.empty()
    on_step = _progress_callback(live_progress)
    if st.button("Analyse starten", type="primary", disabled=not question or not uploads, key="start_free_analysis"):
        try:
            workspace = create_upload_workspace(question, uploads or [], semantic_dedupe)
            state = run_pipeline(workspace, question, on_step=on_step)
            state["input_signature"] = signature
            st.session_state["harness_run"] = state
            st.rerun()
        except Exception as exc:
            st.error(f"Analyse konnte nicht gestartet werden: {exc}")

    state = st.session_state.get("harness_run")
    if state and state.get("input_signature") == signature:
        _render_state(state, on_step)
    elif state:
        st.info("Frage oder Datensatz geändert. Starte die Analyse neu, damit keine alten Ergebnisse angezeigt werden.")
    else:
        with st.container(border=True):
            _badge("blue", "BEREIT")
            st.write("Gib eine Frage ein und lade einen oder mehrere CSV-Datensätze hoch.")

elif page == "Ablauf":
    st.markdown("## Der Ablauf")
    state = st.session_state.get("harness_run")
    if state:
        complete = {item["step"] for item in state["progress"] if item["status"] == "completed"}
        needs_you = state["status"] == "needs_input"
        st.progress(len(complete) / len(STEPS), text=f"{len(complete)} von 8 Schritten abgeschlossen")
    else:
        complete = set()
        needs_you = False
        st.caption("Stelle zuerst eine Frage und lade einen Datensatz hoch.")
    for number, name in STEPS.items():
        title, what, why = STEP_COPY[number]
        if number == 3 and needs_you:
            icon, status = "?", "braucht dich"
        elif number == 6 and state and state["status"] == "quality_failed":
            icon, status = "✗", "fehlgeschlagen"
        elif number in complete:
            icon, status = "✓", "fertig"
        else:
            icon, status = "○", "wartet"
        with st.expander(f"{icon}  {number}. {title} · {status}", expanded=(number == 3 and needs_you)):
            st.write(f"**Was passiert:** {what}")
            st.write(f"**Warum:** {why}")
            st.caption(f"Greift: {STEP_FEATURES[number]}")
            if state:
                _render_step_detail(state, number)
