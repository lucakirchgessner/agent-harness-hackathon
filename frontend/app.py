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
    return {"run": run, "dir": run_dir, "mission": mission, "questions": questions, "open": open_q, "handover": handover,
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


# ---------------------------------------------------------------- live architecture

NODES = {  # id: (x, y, w, h, label, sub)
    "human": (10, 8, 320, 38, "Mensch", "fragt, entscheidet, bestätigt"),
    "agent": (10, 66, 320, 38, "Agent (OpenCode + Modell)", "versteht, fragt ab, formuliert"),
    "guard": (10, 124, 320, 38, "Guardrails", "Berechtigungen + Plugin"),
    "mission": (20, 206, 96, 40, "mission", "Auftrag"), "knowledge": (122, 206, 96, 40, "knowledge", "Wissen"),
    "data_quality": (224, 206, 96, 40, "data_quality", "Fallen, Belege"),
    "risk": (20, 252, 96, 40, "risk", "PII, Injection"), "cost": (122, 252, 96, 40, "cost", "Verbrauch"),
    "handover": (224, 252, 96, 40, "handover", "Übergabe"),
    "data": (10, 326, 100, 38, "Daten", "nur lesend"), "kb": (120, 326, 100, 38, "Wissen", "Entscheidungen"),
    "runs": (230, 326, 100, 38, "Lauf", "Belege, Ergebnis"),
}


def live_position(s: dict) -> tuple[set[str], str]:
    """Which parts of the architecture are active right now, and one sentence saying what happens."""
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
        return {"agent", "guard"}, "Vom Harness abgewiesen: " + last["outcome"][9:110]
    if age > 25:
        return {"agent"}, "Der Agent denkt nach oder schreibt Ergebnisse."
    if cmd.startswith("sql"):
        return {"agent", "guard", "risk", "data", "runs"}, f"Abfrage {last.get('evidence', '')}: Ausgabe wird maskiert, Beleg protokolliert."
    if cmd.startswith("scan"):
        return {"agent", "guard", "risk"}, "Ausgabe-Scan vor dem Schreiben: Personendaten, Injections, Zusagen."
    if cmd.startswith("knowledge"):
        return {"agent", "guard", "knowledge", "kb"}, "Wissensbasis: " + cmd.split()[1] + "."
    if cmd.startswith(("handover", "check")):
        return {"mission", "knowledge", "data_quality", "risk", "cost", "handover", "runs"}, "Prüfungen laufen: Belege neu berechnen, Labels und Zitate prüfen, Ausgaben scannen."
    if cmd.startswith("mission"):
        return {"agent", "guard", "mission"}, "Der Agent liest die Mission."
    return {"agent", "guard"}, cmd[:80]


def architecture_svg(active: set[str], pulse: bool) -> str:
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 340 374" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">',
             '<rect x="10" y="182" width="320" height="120" rx="8" fill="#ffffff" stroke="#9ca3af"/>',
             '<text x="20" y="198" font-size="10.5" font-weight="700" fill="#374151">harness.py · deterministisch, kein Modell</text>']
    for x, y1, y2 in ((170, 46, 66), (170, 104, 124), (170, 162, 182), (60, 302, 326), (170, 302, 326), (280, 302, 326)):
        parts.append(f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2}" stroke="#9ca3af" stroke-width="1.4"/>')
    for node, (x, y, w, h, label, sub) in NODES.items():
        on = node in active
        fill, stroke, text, subtext = ("#111827", "#111827", "#ffffff", "#d1d5db") if on else ("#f9fafb", "#d1d5db", "#374151", "#9ca3af")
        anim = '<animate attributeName="opacity" values="1;0.55;1" dur="1.4s" repeatCount="indefinite"/>' if on and pulse else ""
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="7" fill="{fill}" stroke="{stroke}">{anim}</rect>')
        parts.append(f'<text x="{x + w / 2}" y="{y + 16}" font-size="11.5" font-weight="700" text-anchor="middle" fill="{text}">{label}</text>')
        parts.append(f'<text x="{x + w / 2}" y="{y + 30}" font-size="9.5" text-anchor="middle" fill="{subtext}">{sub}</text>')
    return "".join(parts) + "</svg>"


def live_panel(run: str) -> None:
    s = run_state(run)
    active, note = live_position(s)
    st.markdown("**Live: wo der Harness gerade ist**")
    st.image(architecture_svg(active, s["phase"] == "running"), width=300)
    st.markdown(f'<div class="muted"><b style="color:#111827">Gerade:</b> {html.escape(note)}</div>', unsafe_allow_html=True)
    st.markdown("**Verbrauch dieses Laufs**")
    if s["phase"] == "running" and time.time() - st.session_state.get("cost_poll", 0) > 8:
        st.session_state["cost_poll"] = time.time()
        harness("cost", run=run)                       # asks OpenCode for the session's tokens and cost so far
        s = run_state(run)
    st.markdown(usage_html(usage_of(s)), unsafe_allow_html=True)
    if s["phase"] == "running":
        for t in s["trace"][-2:]:
            st.caption(f"{t['ts'][11:19]} · {t['outcome'][:28]} · {_cmd(t)[:60]}")
    elif st.session_state.get("was_running") == run:   # the agent just finished: final checks, then show the result
        st.session_state.pop("was_running")
        harness("handover", run=run)
        st.rerun()
    if s["phase"] == "running":
        st.session_state["was_running"] = run


# ---------------------------------------------------------------- chat: one run as a conversation

def sources_popover(r: dict, h: dict) -> None:
    """The small icon behind every answer: where it comes from and why."""
    evidence = {e["id"]: e for e in h["details"]["evidence"]}
    decisions = {d["id"]: d for d in h["decisions_applied"]}
    assumptions = {a["id"]: a for a in h["assumptions"]}
    with st.popover("ⓘ", help="Quellen und Gründe"):
        src = r.get("source", {})
        for label, field in (("Definition", "definition"), ("Datenquelle", "data"), ("Filter", "filters"), ("Zitat aus dem Datensatz", "quote")):
            if src.get(field):
                st.markdown(f"**{label}**  \n{src[field]}")
        if r.get("how"):
            st.markdown("**Rechenweg**  \n" + "  \n".join(f"{n}. {step}" for n, step in enumerate(r["how"], 1)))
        for d in r.get("knowledge_refs", []):
            entry = decisions.get(d, {})
            st.markdown(f"**Entscheidung** {kb_link(d)}  \n{html.escape(entry.get('answer', ''))}  \n"
                        f"<span class='muted'>Grund: {html.escape(entry.get('reason', '-'))} · entschieden von {html.escape(entry.get('decided_by', '?'))}, {entry.get('date', '')}</span>",
                        unsafe_allow_html=True)
        for a in r.get("assumptions", []):
            st.markdown(f"**Annahme {a}**  \n{assumptions.get(a, {}).get('text', a)}" if a in assumptions else f"**Annahme**  \n{a}")
        for e in r.get("evidence", []):
            ev = evidence.get(e)
            if ev:
                st.markdown(f"**Beleg {e}** · {ev['rows']} Zeile(n) · {'neu berechnet, identisch' if ev['reproduced'] else 'NICHT reproduziert'}")
                st.code(" ".join(ev["sql"].split()), language="sql", wrap_lines=True)
        for p in r.get("problems", []):
            st.error(p)


def message_result(r: dict, h: dict) -> None:
    color = STATUS_COLOR.get(r["status"], "blue")
    with st.chat_message("assistant"):
        text, icon = st.columns([10, 1.5])
        with text:
            if r.get("question"):
                st.caption(f"{r['id']} · {r['question']}")
            st.markdown(f'<span class="dot" style="background:{DOT[color]}" title="{r["status"]}"></span>{html.escape(str(r["answer"]))}', unsafe_allow_html=True)
            for p in r.get("open_points", []):
                st.caption(f"Offener Punkt: {p}")
        with icon:
            sources_popover(r, h)


def message_question(q: dict, run: str, name: str) -> None:
    with st.chat_message("assistant"):
        st.markdown(f"**Rückfrage:** {q['question']}")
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


def chat(s: dict, name: str) -> None:
    run, m, h = s["run"], s["mission"], s["handover"]
    with st.chat_message("user"):
        st.markdown(m.get("request") or f"Alle Aufgaben des Use Case **{m.get('title', m.get('usecase'))}** ausführen.")
        st.caption(f"Daten: {s['data_dir']} · Lauf {run}")

    traps = [f for f in s["findings"] if f.get("phase") == "profile" and f["type"] not in ("known_decision", "footprint", "ambiguity")]
    decided = [q for q in s["questions"] if q["status"] == "decided"]
    assumed = [q for q in s["questions"] if q["status"] == "assumption"]
    with st.chat_message("assistant"):
        st.markdown("So habe ich den Auftrag verstanden:")
        for t in m.get("tasks", []):
            st.markdown(f"- **{t['id']}** {t['task']}")
        for q in decided:
            st.markdown(f"<span class='muted'>Bereits entschieden {kb_link(q['decision'])}: {html.escape(q['question'])} → {html.escape(q['answer'])}</span>", unsafe_allow_html=True)
        if traps:
            with st.expander(f"{len(traps)} Fallen in den Daten gefunden"):
                st.dataframe([{"ID": f["id"], "Typ": f["type"], "Wo": f["where"], "Was": f["what"], "Datensätze": ", ".join(f.get("records", [])[:6])}
                              for f in traps], hide_index=True, use_container_width=True)
        if assumed:
            with st.expander(f"{len(assumed)} Annahmen, solange niemand anders entscheidet"):
                for q in assumed:
                    st.markdown(f"**{q['assumption_id']}** {q['question']} → {q['answer']}")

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
            st.markdown("Ich arbeite die Mission ab. Rechts siehst du, wo der Harness gerade ist.")
            with st.expander("Mitschrift"):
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
    with st.chat_message("assistant"):
        text = {"PASSED": "Alle Prüfungen bestanden.", "REVIEW": "Einzelne Ergebnisse brauchen einen Menschen, bevor sie verwendet werden.",
                "FAILED": "Diese Ergebnisse nicht verwenden."}[h["status"]]
        st.markdown(f"{badge(color, h['status'])} &nbsp; {text} {summary['items']} Ergebnisse: {summary['verified']} geprüft, "
                    f"{summary['assumption']} geprüft unter einer offengelegten Annahme, {summary['problem']} mit Problem.", unsafe_allow_html=True)
        if h["open_points"]:
            with st.expander(f"{len(h['open_points'])} offene Punkte"):
                st.dataframe([{"Art": p["kind"], "Bezug": p["ref"], "Was": p["text"]} for p in h["open_points"]], hide_index=True, use_container_width=True)
        with st.expander("Was geprüft ist und was nicht"):
            for v in h["verified"]:
                st.markdown(f"{'✓' if v['ok'] else '✗'} **{v['check']}** <span class='muted'>{html.escape(v['detail'])}</span>", unsafe_allow_html=True)
            st.markdown("Nicht geprüft:")
            for n in h["not_verified"]:
                st.markdown(f"- {n}")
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
        folder = st.text_input("Pfad zum Ordner mit CSV-Dateien", key="folder_path", placeholder="/pfad/zum/ordner") if choice == "Anderer Ordner ..." else choice
        st.session_state["data_dir"] = folder
        if folder and not (ROOT / folder).is_dir():
            st.warning("Diesen Ordner gibt es nicht.")
        usecase = usecase_for(folder) if folder else None
        if usecase:
            cfg = configs()[usecase]
            st.caption(f"Für diesen Ordner gibt es eine Konfiguration: {usecase} · {cfg.get('title', '')} (Rückfragen, Annahmen und Fallen-Prüfungen sind hinterlegt).")
            if st.button(f"Alle Aufgaben von {usecase} ausführen"):
                ok, out = harness("mission", "draft", usecase)
                go(run=(RUNS / ".current").read_text().strip()) if ok else st.error(out[-500:])
        elif folder:
            st.caption("Ordner ohne Konfiguration: Der Harness prüft die Daten generisch (Duplikate, Lücken, Formate, Personendaten, Injections).")


def page_knowledge(name: str) -> None:
    selected = param("entry")
    st.markdown(f'<a class="kb" href="?{"&".join(f"{k}={v}" for k, v in {"run": param("run"), "user": param("user")}.items() if v)}" target="_self">← zurück zum Chat</a>', unsafe_allow_html=True)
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


# ---------------------------------------------------------------- app

st.set_page_config(page_title="Agent Harness", page_icon="A", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)
names = run_names()
current = param("run") if param("run") in names else ""

with st.sidebar:
    st.markdown("### Agent Harness")
    if st.button("＋ Neuer Chat", use_container_width=True):
        go(run=None, view=None, entry=None)
    if st.button("Wissen", use_container_width=True):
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
