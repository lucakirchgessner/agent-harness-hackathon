"""Agent Harness UI (Streamlit), built like a coding-agent chat.

Left: the conversation of one run (request, understanding, questions, answers with sources).
Right: a live view of the architecture (where the harness is right now) and the usage of the run.
The UI has no logic of its own. It reads the files of a run and the knowledge base and writes
only through the harness CLI: mission draft, knowledge add / confirm, mission confirm, handover.

Start:  ./start-ui.sh        (or: .venv/bin/python -m streamlit run frontend/app.py)
"""
from __future__ import annotations

import html
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile
from datetime import datetime
from pathlib import Path

import streamlit as st
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import knowledge  # noqa: E402  (read-only: lookups for display)
from harness.core import RUNS, USECASES  # noqa: E402

CSS = """
<style>
  .block-container {padding-top: 2.4rem; padding-bottom: 6rem; max-width: 1320px;}
  [data-testid="stSidebar"] .stButton button {justify-content: flex-start; text-align: left; border: 0; background: transparent; padding: .25rem .4rem; font-size: .86rem;}
  [data-testid="stSidebar"] .stButton button:hover {background: #e5e7eb;}
  .badge {display: inline-block; padding: .12rem .55rem; border-radius: 999px; font-size: .72rem; font-weight: 700; letter-spacing: .04em;}
  .badge-green {background: #dcfce7; color: #166534;} .badge-red {background: #fee2e2; color: #991b1b;}
  .badge-yellow {background: #fef3c7; color: #92400e;} .badge-blue {background: #e5e7eb; color: #111827;}
  .dot {display: inline-block; width: .55rem; height: .55rem; border-radius: 50%; margin-right: .4rem;}
  .muted {color: #6b7280; font-size: .84rem;}
  .usage {display: grid; grid-template-columns: repeat(3, 1fr); gap: .35rem .8rem; font-size: .8rem; color: #374151;}
  .usage b {display: block; font-size: 1rem; color: #111827;}
  [data-testid="stColumn"]:has(.st-key-livepanel) {position: sticky; top: 3.2rem; align-self: flex-start;}
  [data-testid="stPopover"] button {padding: .1rem .45rem; min-height: 0; border-radius: 999px;}
  [data-testid="stPopover"] button [data-testid="stIconMaterial"] {display: none;}
  .value {font-size: 1.7rem; font-weight: 700; color: #111827; line-height: 1.2; margin-bottom: .15rem;}
  .chips {margin-top: .35rem;} .chip {display: inline-block; font-size: .72rem; padding: .08rem .5rem; border-radius: 999px; margin: 0 .3rem .25rem 0;}
  .chip-ok {background: #f3f4f6; color: #374151;} .chip-bad {background: #fee2e2; color: #991b1b; font-weight: 700;}
  .now {background: #111827; color: #f9fafb; border-radius: 8px; padding: .5rem .7rem; font-size: .84rem; margin-bottom: .5rem;}
  .step {font-size: .76rem; line-height: 1.35; padding: .12rem 0; border-bottom: 1px solid #f3f4f6;}
  .step .when {color: #9ca3af; margin-right: .4rem; font-variant-numeric: tabular-nums;} .step .who {font-weight: 700; margin-right: .4rem;}
  a.kb {text-decoration: none; font-weight: 600; color: #111827; border-bottom: 1px solid #9ca3af;}
</style>
"""
STATUS_COLOR = {"PASSED": "green", "REVIEW": "yellow", "FAILED": "red", "verified": "green", "assumption": "yellow", "problem": "red"}
DOT = {"green": "#16a34a", "yellow": "#f59e0b", "red": "#dc2626", "blue": "#9ca3af"}
ACCEPT = "Every answer states the definition, data source and filters used"


# ---------------------------------------------------------------- files and CLI

def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def read_jsonl(path: Path) -> list[dict]:
    out = []
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def env_with_key() -> dict:
    """Environment for child processes. The OpenRouter key comes from .env, never from the UI state."""
    env = dict(os.environ)
    dotenv = ROOT / ".env"
    if dotenv.is_file():
        for line in dotenv.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                env.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return env


def harness(*args: str, run: str | None = None) -> tuple[bool, str]:
    """Call the harness CLI. Every write of the UI goes through here."""
    cmd = [sys.executable, str(ROOT / "harness.py"), *(["--run", run] if run else []), *args]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    return p.returncode == 0, (p.stdout + p.stderr).strip()


def run_names() -> list[str]:
    if not RUNS.is_dir():
        return []
    return sorted((p.name for p in RUNS.iterdir() if (p / "mission.json").is_file()),
                  key=lambda name: name.rsplit("-", 2)[-2:], reverse=True)


def configs() -> dict[str, dict]:
    return {p.stem: (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) for p in sorted(USECASES.glob("*.yaml"))}


def usecase_for(folder: str) -> str | None:
    """The configured use case whose data_dir is this folder, if any."""
    target = (ROOT / folder).resolve()
    for name, cfg in configs().items():
        if cfg.get("data_dir") and (ROOT / cfg["data_dir"]).resolve() == target:
            return name
    return None


def project_for(folder: str) -> tuple[str | None, str]:
    """The project that applies to a folder: by path, or by identical CSV file names (a copied folder)."""
    by_path = usecase_for(folder)
    if by_path:
        return by_path, "den Pfad"
    names = {p.name.lower() for p in (ROOT / folder).glob("*.csv")}
    same = [name for name, cfg in configs().items() if cfg.get("data_dir") and (ROOT / cfg["data_dir"]).is_dir()
            and {p.name.lower() for p in (ROOT / cfg["data_dir"]).glob("*.csv")} == names] if names else []
    return (same[0], "gleiche Dateinamen") if len(same) == 1 else (None, "")


def data_folders() -> list[str]:
    base = ROOT / "data"
    return [str(p.relative_to(ROOT)) for p in sorted(base.iterdir()) if p.is_dir() and any(p.glob("*.csv"))] if base.is_dir() else []


def agent_running(run_dir: Path) -> bool:
    pid = (run_dir / "agent.pid").read_text().strip() if (run_dir / "agent.pid").is_file() else ""
    if not pid.isdigit():
        return False
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    try:        # a finished child stays as a zombie until it is reaped
        return os.waitpid(int(pid), os.WNOHANG) == (0, 0)
    except ChildProcessError:
        return True


def start_agent(run: str, message: str) -> None:
    """Start OpenCode for this run in the background. It works under the permissions in opencode.jsonc."""
    run_dir = RUNS / run
    log = (run_dir / "agent.log").open("a", encoding="utf-8")
    proc = subprocess.Popen(["opencode", "run", "--standalone", "--agent", "harness", "--title", run, message],
                            cwd=ROOT, env={**env_with_key(), "HARNESS_RUN": run}, stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True)
    (run_dir / "agent.pid").write_text(str(proc.pid))


def can_run_agent() -> bool:
    return bool(shutil.which("opencode") and env_with_key().get("OPENROUTER_API_KEY"))


WORK_PROMPT = ("The human confirmed the mission of run {run} in the UI. Run `python3 harness.py mission show` first. "
               "Then continue with step 5 of 'How a run works' in AGENTS.md: work through every task, write the result "
               "files into runs/{run}/ (for more than 40 items in parts result-01.json, result-02.json, ...), run "
               "`python3 harness.py handover`, fix what it reports, and report the final status.")
PROPOSE_PROMPT = ("Run `python3 harness.py mission show` for run {run}. For every question that is OPEN, store your "
                  "recommendation with `python3 harness.py knowledge propose --key <key> --answer \"<one of the options>\" "
                  "--reason \"<one sentence>\" --source \"<source of that option>\"`. Do nothing else: no confirmation, no queries.")


# ---------------------------------------------------------------- navigation (query parameters survive a reload)

def param(name: str, default: str = "") -> str:
    return st.query_params.get(name, default)


def go(**params) -> None:
    for key, value in params.items():
        if value in (None, ""):
            st.query_params.pop(key, None)
        else:
            st.query_params[key] = value
    st.rerun()


def kb_link(entry_id: str) -> str:
    """Link to the entry in the knowledge view."""
    query = "&".join(f"{k}={v}" for k, v in {"view": "wissen", "entry": entry_id, "run": param("run"), "user": param("user")}.items() if v)
    return f'<a class="kb" href="?{query}" target="_self">{html.escape(entry_id)} ↗</a>'


def badge(color: str, label: str) -> str:
    return f'<span class="badge badge-{color}">{html.escape(label)}</span>'


# ---------------------------------------------------------------- state of a run, derived from its files

def live_questions(mission: dict) -> list[dict]:
    out = []
    for q in mission.get("questions", []):
        q = dict(q)
        if mission.get("status") == "draft":
            entry = knowledge.lookup(q["key"])
            if entry:
                q.update(status="decided", decision=entry["id"], answer=entry.get("answer", ""))
            elif q["status"] == "open":
                q["proposal_entry"] = knowledge.lookup(q["key"], "proposed")
        out.append(q)
    return out


def run_state(run: str) -> dict:
    run_dir = RUNS / run
    mission = read_json(run_dir / "mission.json", {}) or {}
    questions = live_questions(mission)
    handover = read_json(run_dir / "handover.json")
    has_results = any(run_dir.glob("result*.json"))
    running = agent_running(run_dir)
    open_q = [q for q in questions if q["status"] == "open"]
    if mission.get("status") != "confirmed":
        phase = "questions" if open_q else "confirm"
    elif running:
        phase = "running"
    elif has_results and handover:
        phase = "done"
    else:
        phase = "ready"
    data_dir = mission.get("data_dir") or (configs().get(mission.get("usecase"), {}) or {}).get("data_dir", "")
    asked = []
    for q in read_jsonl(run_dir / "questions.jsonl"):          # questions the agent asked during the run
        entry = knowledge.lookup(q["key"])
        asked.append({**q, "status": "answered", "decision": entry["id"]} if entry else {**q, "status": "pending"})
    return {"run": run, "dir": run_dir, "mission": mission, "questions": questions, "open": open_q, "handover": handover,
            "asked": asked, "pending": [q for q in asked if q["status"] == "pending"],
            "has_results": has_results, "running": running, "phase": phase, "data_dir": data_dir,
            "findings": (read_json(run_dir / "findings.json", {}) or {}).get("findings", []),
            # the UI's own cost polling is not part of what the agent did
            "trace": [t for t in read_jsonl(run_dir / "trace.jsonl") if not _cmd(t).startswith("cost")],
            "cost": read_json(run_dir / "cost.json", {}) or {}}


def run_label(run: str) -> str:
    mission = read_json(RUNS / run / "mission.json", {}) or {}
    return mission.get("request") or f"{mission.get('title', run)}: alle Aufgaben"


def usage_of(s: dict) -> dict:
    """Usage of a run: model cost and tokens (cost.json) plus what the harness itself counted."""
    cost = (s["handover"] or {}).get("details", {}).get("cost") or {}
    cost = {**cost, **{k: v for k, v in s["cost"].items() if v is not None}}
    tokens = cost.get("tokens") or {}
    trace = s["trace"]
    seconds = cost.get("duration_s")
    if len(trace) > 1:
        seconds = int((datetime.fromisoformat(trace[-1]["ts"]) - datetime.fromisoformat(trace[0]["ts"])).total_seconds())
    return {"cost": cost.get("cost_usd"), "model": cost.get("model"), "in": tokens.get("input", 0), "out": tokens.get("output", 0),
            "reasoning": tokens.get("reasoning", 0), "cache": tokens.get("cache_read", 0),
            "queries": sum(1 for t in trace if _cmd(t).startswith("sql") and t["outcome"] == "ok"),
            "refused": sum(1 for t in trace if t["outcome"].startswith("refused")), "seconds": seconds or 0}


def usage_html(u: dict) -> str:
    cost = f"{u['cost']:.4f} USD" if u["cost"] is not None else "noch offen"
    cells = [("Kosten", cost), ("Tokens Eingabe", f"{u['in']:,}"), ("Tokens Ausgabe", f"{u['out'] + u['reasoning']:,}"),
             ("Cache gelesen", f"{u['cache']:,}"), ("Abfragen", u["queries"]), ("Dauer", f"{u['seconds'] // 60} min {u['seconds'] % 60} s")]
    grid = "".join(f"<div>{label}<b>{value}</b></div>" for label, value in cells).replace(",", ".")
    return f'<div class="usage">{grid}</div><div class="muted" style="margin-top:.4rem">Modell: {html.escape(u["model"] or "noch nicht erfasst")} · {u["refused"]} Aufrufe vom Harness abgewiesen</div>'


def _cmd(t: dict) -> str:
    parts = t["command"].split()
    return " ".join(parts[2:] if parts[:1] == ["--run"] else parts)


# ---------------------------------------------------------------- transparency: where it is, what it did

NODES = {  # id: (x, y, w, h, label, sub)
    "human": (10, 8, 320, 34, "Mensch", "fragt, entscheidet, bestätigt"),
    "agent": (10, 58, 320, 34, "Agent (OpenCode + Modell)", "versteht, fragt ab, formuliert"),
    "guard": (10, 108, 320, 34, "Guardrails", "Berechtigungen + Plugin"),
    "mission": (20, 182, 96, 36, "mission", "Auftrag"), "knowledge": (122, 182, 96, 36, "knowledge", "Wissen"),
    "data_quality": (224, 182, 96, 36, "data_quality", "Fallen, Belege"),
    "risk": (20, 224, 96, 36, "risk", "PII, Injection"), "cost": (122, 224, 96, 36, "cost", "Verbrauch"),
    "handover": (224, 224, 96, 36, "handover", "Übergabe"),
    "data": (10, 290, 100, 34, "Daten", "nur lesend"), "kb": (120, 290, 100, 34, "Wissen", "Entscheidungen"),
    "runs": (230, 290, 100, 34, "Lauf", "Belege, Ergebnis"),
}


def describe(t: dict) -> tuple[str, str, bool]:
    """One trace entry in plain language: (who, what, refused)."""
    from_ui, cmd = t["command"].startswith("--run "), _cmd(t)
    refused = t["outcome"].startswith("refused")
    why = t["outcome"][9:130] if refused else ""

    def arg(flag: str) -> str:
        m = re.search(rf"{flag} (\"[^\"]+\"|\S+)", cmd)
        return m.group(1).strip('"') if m else ""

    who = "Mensch" if from_ui else "Agent"
    if cmd.startswith("mission draft"):
        return "Harness", "Mission entworfen und Daten auf Fallen geprüft", refused
    if cmd.startswith("mission confirm"):
        return "Mensch", f"Bestätigung abgelehnt: {why}" if refused else f"Mission bestätigt von {arg('--by')} und eingefroren", refused
    if cmd.startswith("mission set"):
        return "Mensch", f"Mission angepasst: Abschnitt {arg('--section')}", refused
    if cmd.startswith("mission"):
        return who, "Mission gelesen", refused
    if cmd.startswith("knowledge add"):
        return "Mensch", f"Entscheidung gespeichert: {arg('--key')}", refused
    if cmd.startswith("knowledge confirm"):
        return "Mensch", f"Vorschlag bestätigt: {cmd.split()[2] if len(cmd.split()) > 2 else ''}", refused
    if cmd.startswith("knowledge propose"):
        return "Agent", f"Vorschlag gemacht (gilt erst nach Bestätigung): {arg('--key')}", refused
    if cmd.startswith("knowledge"):
        return who, "Wissen nachgeschlagen: " + " ".join(cmd.split()[2:3]), refused
    if cmd.startswith("sql"):
        if refused:
            return "Harness", f"Abfrage abgewiesen: {why}", True
        return "Agent", f"Abfrage {t.get('evidence', '')}: {t.get('rows', '?')} Zeile(n), Ausgabe maskiert, Beleg protokolliert", False
    if cmd.startswith("scan"):
        return "Harness", f"Schreiben blockiert: {why}" if refused else "Ausgabe vor dem Schreiben geprüft: sauber", refused
    if cmd.startswith("ask"):
        return "Agent", f"Rückfrage an den Menschen: {arg('--key')}", refused
    if cmd.startswith(("handover", "check")):
        return "Harness", "Prüfungen ausgeführt" + (f": {t['status']}" if t.get("status") else ""), refused
    if cmd.startswith("profile"):
        return "Harness", "Daten erneut auf Fallen geprüft", refused
    return who, (f"Abgewiesen: {why}" if refused else cmd[:80]), refused


def live_position(s: dict) -> tuple[set[str], str]:
    """Which parts of the architecture are active right now, and one sentence saying what happens."""
    if s["pending"]:
        return {"human", "agent", "knowledge", "kb"}, f"Der Agent wartet auf deine Antwort: {s['pending'][0]['question'][:90]}"
    if s["phase"] == "questions":
        return {"human", "knowledge", "kb"}, f"Wartet auf deine Entscheidung: {len(s['open'])} Rückfrage(n) offen."
    if s["phase"] == "confirm":
        return {"human", "mission"}, "Alle Punkte geklärt. Wartet auf deine Bestätigung der Mission."
    if s["phase"] == "ready":
        return {"mission", "runs"}, "Mission bestätigt und eingefroren. Der Agent ist noch nicht gestartet."
    if s["phase"] == "done":
        return {"handover", "human", "runs"}, f"Fertig. Handover-Status: {(s['handover'] or {}).get('status', '?')}."
    last = s["trace"][-1] if s["trace"] else None
    if not last:
        return {"agent"}, "Der Agent startet."
    cmd, refused = _cmd(last), last["outcome"].startswith("refused")
    age = (datetime.now().astimezone() - datetime.fromisoformat(last["ts"])).total_seconds()
    if refused:
        return {"agent", "guard"}, describe(last)[1]
    if age > 25:
        return {"agent"}, "Der Agent denkt nach oder schreibt Ergebnisse."
    active = {"agent", "guard"}
    if cmd.startswith("sql"):
        active |= {"risk", "data", "runs"}
    elif cmd.startswith("scan"):
        active |= {"risk"}
    elif cmd.startswith(("knowledge", "ask")):
        active |= {"knowledge", "kb"}
    elif cmd.startswith(("handover", "check")):
        active = {"mission", "knowledge", "data_quality", "risk", "cost", "handover", "runs"}
    elif cmd.startswith("mission"):
        active |= {"mission"}
    return active, describe(last)[1]


def architecture_svg(active: set[str], pulse: bool) -> str:
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 332" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">',
             '<rect x="10" y="158" width="320" height="110" rx="8" fill="#ffffff" stroke="#9ca3af"/>',
             '<text x="20" y="174" font-size="10.5" font-weight="700" fill="#374151">harness.py · deterministisch, kein Modell</text>']
    for x, y1, y2 in ((170, 42, 58), (170, 92, 108), (170, 142, 158), (60, 268, 290), (170, 268, 290), (280, 268, 290)):
        parts.append(f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="#9ca3af" stroke-width="1.4"/>')
    for node, (x, y, w, h, label, sub) in NODES.items():
        on = node in active
        fill, stroke, text, subtext = ("#111827", "#111827", "#ffffff", "#d1d5db") if on else ("#f9fafb", "#d1d5db", "#374151", "#9ca3af")
        anim = '<animate attributeName="opacity" values="1;0.55;1" dur="1.4s" repeatCount="indefinite"/>' if on and pulse else ""
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{fill}" stroke="{stroke}">{anim}</rect>')
        parts.append(f'<text x="{x + w / 2}" y="{y + 15}" font-size="11.5" font-weight="700" text-anchor="middle" fill="{text}">{label}</text>')
        parts.append(f'<text x="{x + w / 2}" y="{y + 28}" font-size="9.5" text-anchor="middle" fill="{subtext}">{sub}</text>')
    return "".join(parts) + "</svg>"


def trajectory(s: dict, height: int | None = 210) -> None:
    """Everything that happened in this run, step by step, newest at the bottom."""
    rows = []
    for t in s["trace"]:
        who, what, refused = describe(t)
        color = "#b91c1c" if refused else "#374151"
        tag = {"Mensch": "#c2410c", "Agent": "#1d4ed8", "Harness": "#111827"}[who]
        rows.append(f'<div class="step"><span class="when">{t["ts"][11:19]}</span><span class="who" style="color:{tag}">{who}</span>'
                    f'<span style="color:{color}">{html.escape(what)}</span></div>')
    with st.container(height=height) if height else st.container():
        st.markdown("".join(rows[-400:]) or '<div class="muted">Noch keine Schritte.</div>', unsafe_allow_html=True)


def live_panel(run: str) -> None:
    s = run_state(run)
    active, note = live_position(s)
    st.markdown(f'<div class="now"><b>Gerade:</b> {html.escape(note)}</div>', unsafe_allow_html=True)
    st.image(architecture_svg(active, s["phase"] == "running"), width=230)
    if s["phase"] == "running" and time.time() - st.session_state.get("cost_poll", 0) > 8:
        st.session_state["cost_poll"] = time.time()
        harness("cost", run=run)                       # asks OpenCode for the session's tokens and cost so far
        s = run_state(run)
    st.markdown("**Verbrauch**")
    st.markdown(usage_html(usage_of(s)), unsafe_allow_html=True)
    refused = sum(1 for t in s["trace"] if t["outcome"].startswith("refused"))
    st.markdown(f"**Verlauf** <span class='muted'>{len(s['trace'])} Schritte, {refused} abgewiesen</span>", unsafe_allow_html=True)
    trajectory(s)
    if s["phase"] == "running":
        st.session_state["was_running"] = run
        if len(s["pending"]) != st.session_state.get("pending_seen", 0):   # a question came in: show it in the chat
            st.session_state["pending_seen"] = len(s["pending"])
            st.rerun()
    elif st.session_state.get("was_running") == run:   # the agent just finished: final checks, then show the result
        st.session_state.pop("was_running")
        harness("handover", run=run)
        st.rerun()


# ---------------------------------------------------------------- chat: one run as a conversation

CHECK_LABEL = {"required_fields": "Pflichtangaben vollständig", "evidence_reproduced": "Abfrage neu berechnet, identisch",
               "value_in_evidence": "Zahl stammt aus der Abfrage", "labels_allowed": "Label zum Datum gültig",
               "quote_found": "Zitat steht im Datensatz", "decisions_cited": "Entscheidung zitiert",
               "output_scan": "keine Personendaten in der Ausgabe"}


def checks_of(r: dict, h: dict) -> list[dict]:
    """The checks this answer passed or failed. Older handovers have no per-result list: derive the basics."""
    if r.get("checks"):
        return r["checks"]
    evidence = {e["id"]: e for e in h["details"]["evidence"]}
    out = []
    if r.get("evidence"):
        out.append({"check": "evidence_reproduced", "ok": all(evidence.get(e, {}).get("reproduced") for e in r["evidence"])})
    if r.get("value") not in (None, "") and r.get("evidence"):
        out.append({"check": "value_in_evidence", "ok": not any("value_not_in_evidence" in p for p in r.get("problems", []))})
    if r.get("knowledge_refs"):
        out.append({"check": "decisions_cited", "ok": not any("decision" in p for p in r.get("problems", []))})
    out.append({"check": "output_scan", "ok": not any(p.startswith(("pii", "injection", "commitment")) for p in r.get("problems", []))})
    return out


def fmt_value(value) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    text = f"{number:,.0f}" if number == int(number) else f"{number:,.3f}".rstrip("0").rstrip(".")
    return text.replace(",", " ")


def sources_popover(r: dict, h: dict) -> None:
    """The small icon behind every answer: where it comes from and why."""
    evidence = {e["id"]: e for e in h["details"]["evidence"]}
    decisions = {d["id"]: d for d in h["decisions_applied"]}
    assumptions = {a["id"]: a for a in h["assumptions"]}
    with st.popover("ⓘ", help="Quellen und Gründe"):
        for d in r.get("knowledge_refs", []):
            entry = decisions.get(d, {})
            st.markdown(f"**Entscheidung** {kb_link(d)}  \n{html.escape(entry.get('answer', ''))}  \n"
                        f"<span class='muted'>Grund: {html.escape(entry.get('reason', '-'))} · entschieden von {html.escape(entry.get('decided_by', '?'))}, {entry.get('date', '')}</span>",
                        unsafe_allow_html=True)
        src = r.get("source", {})
        for label, field in (("Definition", "definition"), ("Datenquelle", "data"), ("Filter", "filters"), ("Zitat aus dem Datensatz", "quote")):
            if src.get(field):
                st.markdown(f"**{label}**  \n{src[field]}")
        if r.get("how"):
            st.markdown("**Rechenweg**  \n" + "  \n".join(f"{n}. {step}" for n, step in enumerate(r["how"], 1)))
        for a in r.get("assumptions", []):
            st.markdown(f"**Annahme {a}**  \n{assumptions[a]['text']}" if a in assumptions else f"**Annahme**  \n{a}")
        for e in r.get("evidence", []):
            ev = evidence.get(e)
            if ev:
                st.markdown(f"**Beleg {e}** · {ev['rows']} Zeile(n) · {'neu berechnet, identisch' if ev['reproduced'] else 'NICHT reproduziert'}")
                st.code(" ".join(ev["sql"].split()), language="sql", wrap_lines=True)
        for c in checks_of(r, h):
            if c.get("detail"):
                st.caption(f"{'✓' if c['ok'] else '✗'} {CHECK_LABEL.get(c['check'], c['check'])}: {c['detail']}")
        for p in r.get("open_points", []):
            st.markdown(f"**Offener Punkt**  \n{p}")
        for p in r.get("problems", []):
            st.error(p)


def message_result(r: dict, h: dict) -> None:
    color = STATUS_COLOR.get(r["status"], "blue")
    with st.chat_message("assistant"):
        text, icon = st.columns([10, 1.5])
        with text:
            if r.get("question"):
                st.caption(f"{r['id']} · {r['question']}")
            dot = f'<span class="dot" style="background:{DOT[color]}" title="{r["status"]}"></span>'
            if r.get("value") not in (None, ""):
                st.markdown(f'<div class="value">{dot}{html.escape(fmt_value(r["value"]))}</div>', unsafe_allow_html=True)
                st.markdown(str(r["answer"]))
            else:
                st.markdown(dot + html.escape(str(r["answer"])), unsafe_allow_html=True)
            chips = "".join(f'<span class="chip {"chip-ok" if c["ok"] else "chip-bad"}">{"✓" if c["ok"] else "✗"} {CHECK_LABEL.get(c["check"], c["check"])}</span>'
                            for c in checks_of(r, h))
            st.markdown(f'<div class="chips">{chips}</div>', unsafe_allow_html=True)
        with icon:
            sources_popover(r, h)


def message_question(q: dict, run: str, name: str, during_run: bool = False) -> None:
    with st.chat_message("assistant"):
        st.markdown(f"**{'Rückfrage aus dem laufenden Lauf' if during_run else 'Rückfrage'}:** {q['question']}")
        if q.get("affects"):
            st.caption("Betrifft: " + ", ".join(q["affects"]))
        proposal = q.get("proposal_entry")
        if proposal:
            st.info(f"Vorschlag des Agenten ({proposal['id']}): **{proposal.get('answer', '')}**  \n{proposal.get('reason', '')}")
            if st.button("Vorschlag übernehmen", key=f"take_{run}_{q['key']}", disabled=not name):
                ok, out = harness("knowledge", "confirm", proposal["id"], "--decided-by", name, run=run)
                st.rerun() if ok else st.error(out.splitlines()[0])
        options = [str(o) for o in q.get("options", [])] + ["Andere Antwort"]
        choice = st.radio("Antwort", options, key=f"opt_{run}_{q['key']}", label_visibility="collapsed")
        answer = st.text_input("Antwort", key=f"txt_{run}_{q['key']}") if choice == "Andere Antwort" else choice
        reason = st.text_input("Begründung", key=f"why_{run}_{q['key']}", placeholder="Warum? Steht später bei jeder Antwort unter den Quellen.")
        if st.button("Entscheidung speichern", key=f"save_{run}_{q['key']}", type="primary", disabled=not (name and answer and reason)):
            ok, out = harness("knowledge", "add", "--key", q["key"], "--answer", answer, "--reason", reason,
                              "--source", f"Entscheidung in der UI, Lauf {run}", "--decided-by", name, run=run)
            st.rerun() if ok else st.error(out.splitlines()[0])
        if not name:
            st.caption("Trage links deinen Namen ein, damit die Entscheidung dir zugeordnet wird.")


def mission_editor(s: dict, name: str) -> None:
    """Before the confirmation the human can change what the mission says."""
    body = (s["dir"] / "mission.md").read_text(encoding="utf-8").split("---", 2)[-1]
    sections = {}
    for part in re.split(r"^## ", body, flags=re.MULTILINE)[1:]:
        title, _, text = part.partition("\n")
        sections[title.strip()] = text.strip()
    with st.expander("Mission anpassen (vor der Bestätigung)"):
        st.caption("Abnahmekriterien und Ergebnisse sind an die Prüfungen gebunden und nicht änderbar.")
        for title, label in (("Goal", "Ziel"), ("Scope", "Im Umfang"), ("Out of scope", "Nicht im Umfang"), ("Rules", "Regeln für diesen Lauf (- ALWAYS: ... / - NEVER: ...)")):
            current = sections.get(title, "")
            text = st.text_area(label, value=current, key=f"edit_{s['run']}_{title}", height=90)
            if text.strip() != current.strip() and st.button(f"{label.split(' (')[0]} speichern", key=f"save_{s['run']}_{title}"):
                ok, out = harness("mission", "set", "--section", title, "--text", text, *(["--by", name] if name else []), run=s["run"])
                st.rerun() if ok else st.error(out[-400:])


def chat(s: dict, name: str) -> None:
    run, m, h = s["run"], s["mission"], s["handover"]
    with st.chat_message("user"):
        st.markdown(m.get("request") or f"Alle Aufgaben des Projekts **{m.get('title', m.get('usecase'))}** ausführen.")
        st.caption(f"Daten: {s['data_dir']} · Projekt: {m.get('usecase')} · Lauf {run}")

    traps = [f for f in s["findings"] if f.get("phase") == "profile" and f["type"] not in ("known_decision", "footprint", "ambiguity")]
    decided = [q for q in s["questions"] if q["status"] == "decided"]
    assumed = [q for q in s["questions"] if q["status"] == "assumption"]
    rules = m.get("rules") or {}
    n_rules = len(rules.get("always", [])) + len(rules.get("never", []))
    with st.chat_message("assistant"):
        st.markdown(f"So habe ich den Auftrag verstanden: **{len(m.get('tasks', []))} Aufgabe(n)**, {len(traps)} Fallen in den Daten, "
                    f"{len(decided)} frühere Entscheidung(en), {len(assumed)} Annahme(n), {n_rules} Projektregel(n).")
        with st.expander("Aufgaben und Abnahmekriterien"):
            for t in m.get("tasks", []):
                st.markdown(f"**{t['id']}** {t['task']}  \n<span class='muted'>Abgenommen, wenn: {html.escape(t['acceptance'])}</span>", unsafe_allow_html=True)
        if n_rules:
            with st.expander(f"{n_rules} Projektregeln"):
                for kind, label in (("always", "IMMER"), ("never", "NIE")):
                    for rule in rules.get(kind, []):
                        st.markdown(f"**{label}** {rule}")
        if decided:
            with st.expander(f"{len(decided)} frühere Entscheidungen, die nicht erneut gefragt werden"):
                for q in decided:
                    st.markdown(f"{kb_link(q['decision'])} {html.escape(q['question'])} → **{html.escape(q['answer'])}**", unsafe_allow_html=True)
        if traps:
            with st.expander(f"{len(traps)} Fallen in den Daten"):
                st.dataframe([{"ID": f["id"], "Typ": f["type"], "Wo": f["where"], "Was": f["what"], "Datensätze": ", ".join(f.get("records", [])[:6])}
                              for f in traps], hide_index=True, use_container_width=True)
        if assumed:
            with st.expander(f"{len(assumed)} Annahmen, solange niemand anders entscheidet"):
                for q in assumed:
                    st.markdown(f"**{q['assumption_id']}** {q['question']} → {q['answer']}")
        if m.get("status") != "confirmed":
            mission_editor(s, name)

    if m.get("status") != "confirmed":
        if s["open"]:
            if st.button("Agent um Vorschläge bitten", disabled=not can_run_agent() or s["running"]):
                start_agent(run, PROPOSE_PROMPT.format(run=run))
                st.rerun()
        for q in s["open"]:
            message_question(q, run, name)
        if not s["open"]:
            with st.chat_message("assistant"):
                st.markdown("Alle Punkte sind geklärt. Mit deiner Bestätigung wird die Mission eingefroren, erst danach kann ich Daten abfragen.")
                label = "Bestätigen und ausführen" if can_run_agent() else "Bestätigen"
                if st.button(label, type="primary", disabled=not name):
                    ok, out = harness("mission", "confirm", "--by", name, run=run)
                    if ok and can_run_agent():
                        start_agent(run, WORK_PROMPT.format(run=run))
                    st.rerun() if ok else st.error(out)
                if not name:
                    st.caption("Trage links deinen Namen ein. Er steht als Bestätigender in der Mission.")
        return

    with st.chat_message("user"):
        st.markdown(f"Mission bestätigt von **{m.get('confirmed_by')}**.")
    for q in s["asked"]:
        if q["status"] == "pending":
            message_question(q, run, name, during_run=True)
        else:
            with st.chat_message("assistant"):
                st.markdown(f"Im Lauf geklärt {kb_link(q['decision'])}: {html.escape(q['question'])}", unsafe_allow_html=True)

    if s["phase"] == "ready":
        with st.chat_message("assistant"):
            if not can_run_agent():
                st.warning("Zum Ausführen fehlen OpenCode oder der OpenRouter-Key (links unter Einstellungen).")
            if st.button("Agent starten", type="primary", disabled=not can_run_agent()):
                start_agent(run, WORK_PROMPT.format(run=run))
                st.rerun()
        return
    if s["phase"] == "running":
        with st.chat_message("assistant"):
            st.markdown("Ich arbeite die Mission ab. Rechts siehst du jeden Schritt. Wenn mir etwas unklar ist, frage ich hier nach.")
            with st.expander("Mitschrift des Agenten"):
                log = (s["dir"] / "agent.log").read_text(encoding="utf-8", errors="replace") if (s["dir"] / "agent.log").is_file() else ""
                st.code(log[-5000:] or "noch leer")
        return

    for c in h["criteria"]:
        mine = [r for r in h["results"] if r["task"] == c["id"]]
        if len(mine) > 25:
            with st.chat_message("assistant"):
                st.markdown(f"**{c['id']}** {c['task']}: {len(mine)} Ergebnisse")
                st.dataframe([{"ID": r["id"], "Labels": ", ".join(map(str, r["labels"])), "Status": r["status"], "Flags": ", ".join(map(str, r["flags"])),
                               "Zitat": r["source"].get("quote", ""), "Offen": "; ".join(r["open_points"] + r["problems"])} for r in mine],
                             hide_index=True, use_container_width=True, height=300)
                pick = st.selectbox("Quellen zu einem Ergebnis", [r["id"] for r in mine], key=f"pick_{run}_{c['id']}")
            message_result(next(r for r in mine if r["id"] == pick), h)
        else:
            for r in mine:
                message_result(r, h)

    color, summary = STATUS_COLOR.get(h["status"], "blue"), h["summary"]
    used = {a for r in h["results"] for a in r.get("assumptions", [])}
    with st.chat_message("assistant"):
        text = {"PASSED": "Alle Prüfungen bestanden.", "REVIEW": "Einzelne Ergebnisse brauchen einen Menschen, bevor sie verwendet werden.",
                "FAILED": "Diese Ergebnisse nicht verwenden."}[h["status"]]
        st.markdown(f"{badge(color, h['status'])} &nbsp; {text} {summary['items']} Ergebnisse, {summary['problem']} mit Problem.", unsafe_allow_html=True)
        if h["open_points"]:
            with st.expander(f"{len(h['open_points'])} offene Punkte"):
                st.dataframe([{"Art": p["kind"], "Bezug": p["ref"], "Was": p["text"]} for p in h["open_points"]], hide_index=True, use_container_width=True)
        shown = [a for a in h["assumptions"] if a["id"] in used]
        if shown:
            with st.expander(f"{len(shown)} Annahmen, auf denen Ergebnisse beruhen"):
                for a in shown:
                    st.markdown(f"**{a['id']}** {a['text']}")
        with st.expander("Was geprüft ist und was nicht"):
            for v in h["verified"]:
                st.markdown(f"{'✓' if v['ok'] else '✗'} **{v['check']}** <span class='muted'>{html.escape(v['detail'])}</span>", unsafe_allow_html=True)
            st.markdown("Nicht geprüft:")
            for n in h["not_verified"]:
                st.markdown(f"- {n}")
        with st.expander(f"Verlauf: alle {len(s['trace'])} Schritte dieses Laufs"):
            trajectory(s, height=None)
        st.markdown(usage_html(usage_of(s)), unsafe_allow_html=True)
        st.write("")
        a, b, c, d = st.columns([2, 1.3, 1.3, 2])
        a.download_button("Handover als Markdown", (s["dir"] / "handover.md").read_text(encoding="utf-8"), file_name=f"{run}-handover.md", mime="text/markdown", type="primary")
        b.download_button("JSON", (s["dir"] / "handover.json").read_text(encoding="utf-8"), file_name=f"{run}-handover.json", mime="application/json")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(s["dir"].iterdir()):
                if path.is_file() and path.name != "agent.pid":
                    bundle.write(path, f"{run}/{path.name}")
        c.download_button("Audit-Zip", buffer.getvalue(), file_name=f"{run}-audit.zip", mime="application/zip")
        if d.button("Prüfungen neu ausführen"):
            harness("handover", run=run)
            st.rerun()


def new_chat() -> None:
    with st.chat_message("assistant"):
        st.markdown("Worauf soll ich arbeiten? Wähle den Ordner mit den Daten und stelle unten deine Frage.")
        folders = data_folders()
        choice = st.selectbox("Datenordner", folders + ["Anderer Ordner ..."], key="folder_choice")
        folder = st.text_input("Pfad zum Ordner mit CSV-Dateien", key="folder_path", placeholder="/pfad/zum/ordner").strip() if choice == "Anderer Ordner ..." else choice
        st.session_state["data_dir"] = folder if folder and (ROOT / folder).is_dir() else ""
        if folder and not (ROOT / folder).is_dir():
            st.warning("Diesen Ordner gibt es nicht.")
            return
        if not folder:
            return
        project, how = project_for(folder)
        if project:
            cfg = configs()[project]
            asks = sum(1 for p in cfg.get("decision_points") or [] if p.get("blocking", True))
            rules = cfg.get("rules") or {}
            st.markdown(f"Projekt **{project}** · {cfg.get('title', '')} <span class='muted'>(erkannt über {how})</span>  \n"
                        f"<span class='muted'>{len(cfg.get('tasks') or {})} Aufgaben · {asks} Rückfragen · {len(cfg.get('decision_points') or []) - asks} Annahmen · "
                        f"{len(rules.get('always', [])) + len(rules.get('never', []))} Regeln</span>", unsafe_allow_html=True)
            a, b = st.columns(2)
            if (cfg.get("tasks") or {}) and a.button(f"Alle Aufgaben von {project} ausführen"):
                ok, out = harness("mission", "draft", project, "--data", folder)
                go(run=(RUNS / ".current").read_text().strip()) if ok else st.error(out[-500:])
            if b.button("Projekt ansehen und bearbeiten"):
                go(view="projekt", project=project)
        else:
            st.markdown("Für diesen Ordner gibt es noch kein Projekt. <span class='muted'>Ohne Projekt prüft der Harness die Daten generisch "
                        "und stellt keine fachlichen Rückfragen.</span>", unsafe_allow_html=True)
            if st.button("Projekt für diesen Ordner anlegen", type="primary"):
                ok, out = harness("project", "init", "--data", folder)
                if ok:
                    go(view="projekt", project=project_for(folder)[0] or "")
                st.error(out[-500:])


# ---------------------------------------------------------------- pages: knowledge and projects

def back_link() -> None:
    query = "&".join(f"{k}={v}" for k, v in {"run": param("run"), "user": param("user")}.items() if v)
    st.markdown(f'<a class="kb" href="?{query}" target="_self">← zurück zum Chat</a>', unsafe_allow_html=True)


def page_knowledge(name: str) -> None:
    selected = param("entry")
    back_link()
    st.markdown("## Wissen")
    st.caption(f"{knowledge.KNOWLEDGE_DIR}/decisions.md · eine Entscheidung je unklarem Punkt. Nur bestätigte Einträge werden angewandt.")
    entries = knowledge.load("decisions") + knowledge.load("learnings")
    if selected and not any(e["id"] == selected for e in entries):
        st.info(f"{selected} steht nicht in dieser Wissensbasis. Die Beispielläufe nutzen Testentscheidungen aus `examples/`.")
    if not entries:
        st.info("Noch keine Entscheidungen. Der erste Lauf stellt alle offenen Fragen.")
    for e in sorted(entries, key=lambda e: e["id"] != selected):
        with st.container(border=True):
            color = {"confirmed": "green", "proposed": "yellow"}.get(e.get("status"), "blue")
            mark = " &nbsp; " + badge("blue", "AUSGEWÄHLT") if e["id"] == selected else ""
            st.markdown(f"**{e['id']}** · `{e['key']}` &nbsp; {badge(color, e.get('status', '').upper())}{mark}", unsafe_allow_html=True)
            st.markdown(f"{e.get('question', '')}  \n**→ {e.get('answer', '')}**")
            st.markdown(f"<span class='muted'>Grund: {html.escape(e.get('reason', '-'))}<br>Quelle: {html.escape(e.get('source', '-'))}<br>"
                        f"{html.escape(e.get('decided_by', 'noch nicht bestätigt'))} · {e.get('date', '')} · Lauf {e.get('run', '-')}</span>", unsafe_allow_html=True)
            if e.get("status") == "proposed" and st.button("Bestätigen", key=f"confirm_{e['id']}", disabled=not name):
                ok, out = harness("knowledge", "confirm", e["id"], "--decided-by", name)
                st.rerun() if ok else st.error(out.splitlines()[0])


def page_projects() -> None:
    """The definition of a project: goal, rules, unclear points, trap checks. Viewable and editable."""
    back_link()
    st.markdown("## Projekte")
    st.caption("Ein Projekt ist eine Datei `usecases/<id>.yaml`. Sie ist das Einzige, was sich je Use Case ändert: Ziel, Regeln, "
               "unklare Punkte und die Fallen-Prüfungen. Der Kern bleibt gleich.")
    cfgs = configs()
    with st.expander("Neues Projekt aus einem Datenordner anlegen", expanded=not cfgs):
        folder = st.text_input("Pfad zum Ordner mit CSV-Dateien", key="init_folder")
        new_id = st.text_input("Kurzname (optional)", key="init_name")
        if st.button("Projekt anlegen", disabled=not folder):
            ok, out = harness("project", "init", "--data", folder, *(["--name", new_id] if new_id else []))
            if ok:
                go(project=new_id or project_for(folder)[0] or "")
            st.error(out[-500:])
    if not cfgs:
        return
    ids = list(cfgs)
    pid = st.selectbox("Projekt", ids, index=ids.index(param("project")) if param("project") in ids else 0,
                       format_func=lambda i: f"{i} · {cfgs[i].get('title', '')}")
    cfg = cfgs[pid]
    st.caption(f"Datei: usecases/{pid}.yaml · Daten: {cfg.get('data_dir', '')}")

    def lines(value) -> str:
        return "\n".join(str(v) for v in (value or []))

    rules = cfg.get("rules") or {}
    fields = [("title", "Titel", cfg.get("title", ""), False), ("goal", "Ziel", " ".join(str(cfg.get("goal", "")).split()), True),
              ("rules.always", "Regeln: der Agent muss IMMER (eine Regel je Zeile)", lines(rules.get("always")), True),
              ("rules.never", "Regeln: der Agent darf NIE (eine Regel je Zeile)", lines(rules.get("never")), True),
              ("risk.forbidden_phrases", "Verbotene Formulierungen in Ausgaben, vom Code erzwungen (ein Muster je Zeile)", lines((cfg.get("risk") or {}).get("forbidden_phrases")), True),
              ("scope", "Im Umfang (ein Punkt je Zeile)", lines(cfg.get("scope")), True),
              ("out_of_scope", "Nicht im Umfang (ein Punkt je Zeile)", lines(cfg.get("out_of_scope")), True)]
    st.markdown("### Ziel und Regeln")
    changed = []
    for field, label, current, multi in fields:
        text = st.text_area(label, value=current, key=f"p_{pid}_{field}", height=100) if multi else st.text_input(label, value=current, key=f"p_{pid}_{field}")
        if text.strip() != current.strip():
            changed.append((field, text))
    if st.button("Änderungen speichern", type="primary", disabled=not changed):
        errors = [out for field, text in changed for ok, out in [harness("project", "set", pid, "--field", field, "--text", text)] if not ok]
        st.rerun() if not errors else st.error("\n".join(e[-300:] for e in errors))
    st.caption("Regeln gelten ab der nächsten Mission. Sie stehen dann in der Mission, die der Agent liest und die du bestätigst.")

    points = cfg.get("decision_points") or []
    st.markdown(f"### Unklare Punkte: {len(points)}")
    st.caption("„Fragen“ hält den Lauf vor dem Start an, bis ein Mensch entschieden hat. „Annehmen“ nutzt den Standard und weist ihn im Ergebnis aus.")
    for p in points:
        with st.container(border=True):
            mode = badge("yellow", "FRAGEN") if p.get("blocking", True) else badge("blue", "ANNEHMEN")
            left, right = st.columns([8, 1])
            left.markdown(f"{mode} &nbsp; `{p['key']}`  \n{html.escape(p.get('question', ''))}"
                          + (f"  \n<span class='muted'>Standard: {html.escape(str(p.get('default')))}</span>" if p.get("default") else "")
                          + (f"  \n<span class='muted'>Optionen: {html.escape(' / '.join(map(str, p['options'])))}</span>" if p.get("options") else ""),
                          unsafe_allow_html=True)
            if right.button("Entfernen", key=f"rm_{pid}_{p['key']}"):
                ok, out = harness("project", "set", pid, "--remove-decision-point", p["key"])
                st.rerun() if ok else st.error(out[-300:])
    with st.expander("Unklaren Punkt hinzufügen"):
        key = st.text_input("Schlüssel", value=f"{pid}.", key=f"dp_key_{pid}", help="<projekt>.<thema>.<detail>, z. B. uc1.market.definition")
        question = st.text_input("Frage", key=f"dp_q_{pid}")
        options = st.text_area("Optionen (eine je Zeile, optional)", key=f"dp_o_{pid}", height=80)
        mode = st.radio("Modus", ["Fragen", "Annehmen"], horizontal=True, key=f"dp_m_{pid}")
        default = st.text_input("Standard-Annahme", key=f"dp_d_{pid}") if mode == "Annehmen" else ""
        match = st.text_input("Gilt für Anfragen, die dieses Wort enthalten (optional)", key=f"dp_t_{pid}")
        if st.button("Hinzufügen", disabled=not (key and question and (mode == "Fragen" or default))):
            point = {"key": key, "question": question, "blocking": mode == "Fragen", "options": [o.strip() for o in options.splitlines() if o.strip()]}
            if default:
                point["default"] = default
            if match:
                point.update(term=match, match=re.escape(match))
            ok, out = harness("project", "set", pid, "--decision-point", json.dumps(point, ensure_ascii=False))
            st.rerun() if ok else st.error(out[-300:])

    tasks = cfg.get("tasks") or {}
    with st.expander(f"Aufgaben und ihre Prüfregeln: {len(tasks)}"):
        if not tasks:
            st.caption("Keine festen Aufgaben. Das Projekt wird mit freien Anfragen im Chat benutzt.")
        for tid, t in tasks.items():
            t = t or {}
            st.markdown(f"**{tid}** {t.get('deliverable', '')}  \n<span class='muted'>Pflichtfelder: {', '.join(t.get('required_fields', []))}"
                        f"{' · Zahl muss aus der Abfrage stammen' if t.get('verify_value') else ''}"
                        f"{' · Labels werden gegen eine Referenz geprüft' if t.get('allowed_labels_sql') else ''}"
                        f"{' · Zitate werden im Datensatz gesucht' if t.get('quote_source_sql') else ''}</span>", unsafe_allow_html=True)
    profile = cfg.get("profile") or {}
    with st.expander(f"Fallen-Prüfungen: {len(profile.get('relations', []))} Beziehungen, {len(profile.get('conflicts', []))} Definitionstabellen, {len(profile.get('checks', []))} eigene Prüfungen"):
        st.caption("Zusätzlich prüft der Harness jede Tabelle automatisch auf Duplikate, Lücken, Datumsformate, Schreibvarianten, Personendaten und Injections.")
        for rel in profile.get("relations", []):
            st.markdown(f"- Beziehung: `{rel['from']}` → `{rel['to']}` (verwaiste Datensätze)")
        for con in profile.get("conflicts", []):
            st.markdown(f"- Widersprüche in `{con['table']}`: gleicher Wert in `{con['group_by']}` mit unterschiedlichem `{con['value']}`")
        for chk in profile.get("checks", []):
            st.markdown(f"- `{chk['id']}` ({chk.get('type')}): {chk.get('what', '').replace('{n}', 'n')}")


# ---------------------------------------------------------------- app

st.set_page_config(page_title="Agent Harness", page_icon="A", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)
names = run_names()
current = param("run") if param("run") in names else ""

with st.sidebar:
    st.markdown("### Agent Harness")
    if st.button("＋ Neuer Chat", use_container_width=True):
        go(run=None, view=None, entry=None)
    if st.button("Projekte: Ziel, Regeln, Rückfragen", use_container_width=True):
        go(view="projekt", entry=None)
    if st.button("Wissen: Entscheidungen", use_container_width=True):
        go(view="wissen", entry=None)
    user = st.text_input("Dein Name", value=param("user"), help="Steht als Entscheider und Bestätigender in Wissen und Mission.").strip()
    if user != param("user"):
        go(user=user)
    st.markdown("<div class='muted' style='margin-top:.8rem'>Läufe</div>", unsafe_allow_html=True)
    total_cost, total_tokens = 0.0, 0
    for name_ in names:
        cost_ = read_json(RUNS / name_ / "cost.json", {}) or {}
        total_cost += cost_.get("cost_usd") or 0
        total_tokens += sum((cost_.get("tokens") or {}).get(k, 0) for k in ("input", "output", "reasoning"))
        status = (read_json(RUNS / name_ / "handover.json", {}) or {}).get("status")
        mark = {"PASSED": ":green[●]", "REVIEW": ":orange[●]", "FAILED": ":red[●]"}.get(status, ":gray[○]")
        if st.button(f"{mark} {run_label(name_)[:44]}", key=f"run_{name_}", use_container_width=True, help=name_):
            go(run=name_, view=None, entry=None)
    st.markdown(f"<div class='muted' style='margin-top:.8rem'>Verbrauch aller Läufe<br><b style='color:#111827'>{total_cost:.4f} USD · {total_tokens:,} Tokens</b></div>".replace(",", "."),
                unsafe_allow_html=True)
    with st.expander("Einstellungen"):
        has_opencode, has_key = bool(shutil.which("opencode")), bool(env_with_key().get("OPENROUTER_API_KEY"))
        st.markdown(f"{'✓' if has_opencode else '✗'} OpenCode installiert  \n{'✓' if has_key else '✗'} OpenRouter-Key vorhanden")
        if not has_opencode:
            st.caption("`npm install -g @opencode/cli`")
        if not has_key:
            new_key = st.text_input("OpenRouter-Key", type="password", help="Wird nur lokal in .env gespeichert (steht in .gitignore).")
            if st.button("In .env speichern", disabled=not new_key.startswith("sk-or-")):
                fd = os.open(ROOT / ".env", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                os.write(fd, f"OPENROUTER_API_KEY={new_key}\n".encode())
                os.close(fd)
                st.rerun()

if param("view") == "wissen":
    page_knowledge(user)
    st.stop()
if param("view") == "projekt":
    page_projects()
    st.stop()

if current:
    state = run_state(current)
    st.session_state["data_dir"] = state["data_dir"]
    left, right = st.columns([2.3, 1], gap="large")
    with left:
        chat(state, user)
    with right.container(key="livepanel"):
        st.fragment(live_panel, run_every=2 if state["phase"] == "running" else None)(current)
else:
    new_chat()

folder_now = st.session_state.get("data_dir") or ""
request = st.chat_input(f"Frage an die Daten in {folder_now} ..." if folder_now else "Wähle zuerst einen Datenordner ...", disabled=not folder_now)
if request:
    ok, out = harness("mission", "draft", "--data", folder_now, "--prompt", request)
    if ok:
        go(run=(RUNS / ".current").read_text().strip(), view=None, entry=None)
    st.error(out[-600:])
