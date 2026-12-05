"""Agent Harness UI (Streamlit).

The UI has no logic of its own. It reads the files of a run (runs/<run>/*.json) and the
knowledge base, and it writes only through the harness CLI:
  mission draft, knowledge add / confirm, mission confirm, handover.
The agent itself is OpenCode; the UI starts it and shows its progress.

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
import zipfile
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import knowledge  # noqa: E402  (read-only use: lookups for display)
from harness.core import RUNS, USECASES  # noqa: E402

STEPS = {
    1: ("Auftrag verstehen", "Der Harness übersetzt den Use Case in eine Mission mit Ziel, Aufgaben und Abnahmekriterien.", "Damit die KI das richtige Problem löst."),
    2: ("Wissen holen", "Frühere Entscheidungen und Hinweise werden geladen und in die Mission geschrieben.", "Damit nichts zweimal geklärt werden muss."),
    3: ("Unklares klären", "Wo es mehrere Deutungen gibt, fragt der Harness nach oder legt die Annahme offen.", "Raten ist verboten."),
    4: ("Daten prüfen", "Code findet Duplikate, Lücken, Schreibvarianten, Widersprüche, Personendaten und Injections.", "Fallen werden gemeldet, nicht versteckt."),
    5: ("Ausführen", "Der Agent arbeitet die Mission ab. Daten erreicht er nur über maskierte SQL-Abfragen mit Beleg-ID.", "KI versteht, Code rechnet exakt."),
    6: ("Gegenprüfen", "Jede Zahl wird aus ihrer Abfrage neu berechnet, jedes Label und Zitat gegen die Quelle geprüft.", "Selbstauskunft ist kein Beleg."),
    7: ("Übergeben", "Du bekommst Ergebnis, Belege, Annahmen, offene Punkte und was geprüft ist.", "Damit du Verantwortung übernehmen kannst."),
    8: ("Lernen", "Deine Antworten werden als Entscheidungen gespeichert.", "Beim nächsten Lauf weiß das System es schon."),
}
FEATURES = [
    ("?", "Stop & Ask", "Fragt nach, wenn Definitionen oder Begriffe unklar sind. Du entscheidest."),
    ("⌕", "Trap Detector", "Findet Lücken, Duplikate und widersprüchliche Daten, bevor der Agent startet."),
    ("⛨", "Data Shield", "Maskiert persönliche Daten und entfernt eingeschleuste Anweisungen."),
    ("Σ", "Exact Compute", "Jede Zahl stammt aus einer protokollierten Abfrage und wird nachgerechnet."),
    ("↻", "Shared Memory", "Entscheidungen werden einmal getroffen und in jedem späteren Lauf zitiert."),
    ("▮", "Trust Handover", "Status aus den Prüfungen: Ergebnis, Belege, Annahmen, offene Punkte, Kosten."),
]
CSS = """
<style>
  .block-container {padding-top: 2.2rem; max-width: 1180px;}
  .eyebrow {letter-spacing: .18em; font-size: .72rem; color: #6b7280; font-weight: 600;}
  .subtitle {color: #4b5563; margin-top: -.6rem; margin-bottom: 1.2rem;}
  .badge {display: inline-block; padding: .18rem .6rem; border-radius: 999px; font-size: .75rem; font-weight: 700; letter-spacing: .04em;}
  .badge-green {background: #dcfce7; color: #166534;} .badge-red {background: #fee2e2; color: #991b1b;}
  .badge-yellow {background: #fef3c7; color: #92400e;} .badge-blue {background: #e5e7eb; color: #111827;}
  .feature-icon {font-size: 1.3rem; color: #111827;}
  .answer {font-size: 1.15rem; font-weight: 600; color: #111827; line-height: 1.45;}
  .dot {display: inline-block; width: .6rem; height: .6rem; border-radius: 50%; margin-right: .45rem;}
  .step {border: 1px solid #e5e7eb; border-radius: 10px; padding: .5rem .6rem; text-align: center; font-size: .8rem; min-height: 4.2rem;}
  .step b {display: block; font-size: 1rem;}
  .step-done {background: #f3f4f6;} .step-you {background: #fef3c7; border-color: #f59e0b;} .step-run {background: #dbeafe; border-color: #3b82f6;}
</style>
"""
STATUS_COLOR = {"PASSED": "green", "REVIEW": "yellow", "FAILED": "red", "verified": "green", "assumption": "yellow", "problem": "red"}
DOT = {"green": "#16a34a", "yellow": "#f59e0b", "red": "#dc2626", "blue": "#6b7280"}


# ---------------------------------------------------------------- helpers: files and CLI

def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def read_jsonl(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def env_with_key() -> dict:
    """Environment for child processes: the OpenRouter key comes from .env, never from the UI state."""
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


def runs() -> list[str]:
    if not RUNS.is_dir():
        return []
    return sorted((p.name for p in RUNS.iterdir() if (p / "mission.json").is_file()),
                  key=lambda name: name.split("-", 1)[-1], reverse=True)


def usecases() -> dict[str, str]:
    import yaml
    out = {}
    for path in sorted(USECASES.glob("*.yaml")):
        out[path.stem] = (yaml.safe_load(path.read_text(encoding="utf-8")) or {}).get("title", path.stem)
    return out


def live_questions(mission: dict) -> list[dict]:
    """Questions of the mission, with the current state of the knowledge base while it is a draft."""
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


def agent_running(run_dir: Path) -> bool:
    pid = (run_dir / "agent.pid").read_text().strip() if (run_dir / "agent.pid").is_file() else ""
    if not pid.isdigit():
        return False
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    # a finished child stays as a zombie until it is reaped
    try:
        return os.waitpid(int(pid), os.WNOHANG) == (0, 0)
    except ChildProcessError:
        return True


def start_agent(run: str, message: str) -> None:
    """Start OpenCode for this run in the background. It works under the permissions in opencode.jsonc."""
    run_dir = RUNS / run
    log = (run_dir / "agent.log").open("a", encoding="utf-8")
    env = {**env_with_key(), "HARNESS_RUN": run}
    proc = subprocess.Popen(["opencode", "run", "--standalone", "--agent", "harness", "--title", run, message],
                            cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    (run_dir / "agent.pid").write_text(str(proc.pid))


WORK_PROMPT = ("The human confirmed the mission of run {run} in the UI. Run `python3 harness.py mission show` first. "
               "Then continue with step 5 of 'How a run works' in AGENTS.md: work through every task, write the result "
               "files into runs/{run}/ (for more than 40 items in parts result-01.json, result-02.json, ...), run "
               "`python3 harness.py handover`, fix what it reports, and report the final status.")
PROPOSE_PROMPT = ("Run `python3 harness.py mission show` for run {run}. For every question that is OPEN, store your "
                  "recommendation with `python3 harness.py knowledge propose --key <key> --answer \"<one of the options>\" "
                  "--reason \"<one sentence>\" --source \"<source of that option>\"`. Do nothing else: no confirmation, no queries.")


def badge(color: str, label: str) -> None:
    st.markdown(f'<span class="badge badge-{color}">{html.escape(label)}</span>', unsafe_allow_html=True)


# ---------------------------------------------------------------- state of a run, derived from its files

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
    return {"run": run, "dir": run_dir, "mission": mission, "questions": questions, "open": open_q,
            "handover": handover, "has_results": has_results, "running": running, "phase": phase,
            "findings": (read_json(run_dir / "findings.json", {}) or {}).get("findings", [])}


def step_status(s: dict) -> dict[int, str]:
    """done | you | run | wait for each of the eight steps."""
    confirmed = s["mission"].get("status") == "confirmed"
    done = s["phase"] == "done"
    return {1: "done", 2: "done", 3: "you" if s["open"] else "done", 4: "done",
            5: "run" if s["phase"] == "running" else "done" if s["has_results"] else "you" if not confirmed and not s["open"] else "wait",
            6: "done" if done else "wait", 7: "done" if done else "wait",
            8: "done" if confirmed and any(q["status"] == "decided" for q in s["questions"]) else "wait"}


def stepper(s: dict) -> None:
    status = step_status(s)
    icons = {"done": "✓", "you": "?", "run": "…", "wait": "○"}
    labels = {"done": "fertig", "you": "braucht dich", "run": "läuft", "wait": "wartet"}
    for col, (n, (title, _, _)) in zip(st.columns(8, gap="small"), STEPS.items()):
        css = {"done": "step-done", "you": "step-you", "run": "step-run"}.get(status[n], "")
        col.markdown(f'<div class="step {css}"><b>{icons[status[n]]}</b>{n}. {html.escape(title)}<br><span style="color:#6b7280">{labels[status[n]]}</span></div>',
                     unsafe_allow_html=True)


# ---------------------------------------------------------------- sections

def section_mission(s: dict) -> None:
    m = s["mission"]
    st.markdown("### So habe ich den Auftrag verstanden")
    st.write(m.get("goal", ""))
    st.dataframe([{"Aufgabe": t["id"], "Was": t["task"], "Abgenommen, wenn": t["acceptance"], "Ergebnisse": t["items"]}
                  for t in m.get("tasks", [])], hide_index=True, use_container_width=True)
    with st.expander("Mission im Wortlaut (mission.md)"):
        st.markdown((s["dir"] / "mission.md").read_text(encoding="utf-8").split("---", 2)[-1])


def section_traps(s: dict, expanded: bool = False) -> None:
    traps = [f for f in s["findings"] if f.get("phase") == "profile" and f["type"] not in ("known_decision", "footprint", "ambiguity")]
    counts: dict[str, int] = {}
    for f in traps:
        counts[f["type"]] = counts.get(f["type"], 0) + 1
    with st.expander(f"Gefundene Fallen in den Daten: {len(traps)}  ·  " + ", ".join(f"{n} × {t}" for t, n in sorted(counts.items())), expanded=expanded):
        st.dataframe([{"ID": f["id"], "Typ": f["type"], "Schwere": f["severity"], "Wo": f["where"], "Was": f["what"],
                       "Datensätze": ", ".join(f.get("records", [])[:8]), "Umgang": f["status"]} for f in traps],
                     hide_index=True, use_container_width=True)


def section_questions(s: dict, name: str) -> None:
    run = s["run"]
    decided = [q for q in s["questions"] if q["status"] == "decided"]
    assumed = [q for q in s["questions"] if q["status"] == "assumption"]
    if s["open"]:
        st.markdown(f"### Rückfragen: {len(s['open'])} offen")
        st.caption("Der Harness rät nicht. Jede Antwort wird als Entscheidung gespeichert und in späteren Läufen nicht erneut gefragt.")
        can_run = shutil.which("opencode") and env_with_key().get("OPENROUTER_API_KEY")
        if st.button("Agent um Vorschläge bitten", disabled=not can_run or s["running"], help="Der Agent schlägt je Frage eine Option mit Begründung vor. Du entscheidest."):
            start_agent(run, PROPOSE_PROMPT.format(run=run))
            st.rerun()
        if s["running"]:
            st.info("Der Agent erarbeitet Vorschläge ...")
    for q in s["open"]:
        with st.container(border=True):
            st.markdown(f"**{q['question']}**")
            if q.get("affects"):
                st.caption("Betrifft: " + ", ".join(q["affects"]))
            proposal = q.get("proposal_entry")
            if proposal:
                st.info(f"Vorschlag des Agenten ({proposal['id']}): **{proposal.get('answer', '')}**  \n{proposal.get('reason', '')}")
                if st.button("Vorschlag übernehmen", key=f"take_{run}_{q['key']}", disabled=not name):
                    ok, out = harness("knowledge", "confirm", proposal["id"], "--decided-by", name, run=run)
                    (st.success if ok else st.error)(out.splitlines()[0])
                    st.rerun()
            options = [str(o) for o in q.get("options", [])] + ["Andere Antwort"]
            choice = st.radio("Antwort", options, key=f"opt_{run}_{q['key']}", label_visibility="collapsed")
            answer = st.text_input("Antwort", key=f"txt_{run}_{q['key']}") if choice == "Andere Antwort" else choice
            reason = st.text_input("Begründung (Pflicht, steht später im Handover)", key=f"why_{run}_{q['key']}")
            if st.button("Entscheidung speichern", key=f"save_{run}_{q['key']}", type="primary", disabled=not (name and answer and reason)):
                ok, out = harness("knowledge", "add", "--key", q["key"], "--answer", answer, "--reason", reason,
                                  "--source", f"Entscheidung in der UI, Lauf {run}", "--decided-by", name, run=run)
                (st.success if ok else st.error)(out.splitlines()[0])
                st.rerun()
    if decided:
        with st.expander(f"Bereits entschieden: {len(decided)} (wird nicht erneut gefragt)", expanded=not s["open"]):
            for q in decided:
                st.markdown(f"**{q['decision']}** · {q['question']}  \n→ {q['answer']}" + (f"  \n<span style='color:#6b7280'>betrifft {', '.join(q['affects'])}</span>" if q.get("affects") else ""), unsafe_allow_html=True)
    if assumed:
        with st.expander(f"Annahmen: {len(assumed)} (gelten, solange niemand anders entscheidet)"):
            for q in assumed:
                st.markdown(f"**{q['assumption_id']}** · {q['question']}  \n→ {q['answer']}")
            st.caption("Ändern: als Entscheidung speichern (python3 harness.py knowledge add --key <key> ...) und eine neue Mission starten.")


def section_confirm(s: dict, name: str) -> None:
    st.markdown("### Mission bestätigen")
    st.write("Alle Rückfragen sind beantwortet. Mit deiner Bestätigung wird die Mission eingefroren. Erst danach kann der Agent Daten abfragen.")
    if st.button("Mission bestätigen", type="primary", disabled=not name):
        ok, out = harness("mission", "confirm", "--by", name, run=s["run"])
        (st.success if ok else st.error)(out.splitlines()[0])
        st.rerun()
    if not name:
        st.caption("Trage links deinen Namen ein. Er steht als Bestätigender in der Mission.")


def section_run(s: dict) -> None:
    run, run_dir = s["run"], s["dir"]
    opencode = shutil.which("opencode")
    key = env_with_key().get("OPENROUTER_API_KEY")
    if s["phase"] == "ready":
        st.markdown("### Agent starten")
        st.write(f"Die Mission ist bestätigt von **{s['mission'].get('confirmed_by')}**. Der Agent arbeitet jetzt die Aufgaben ab.")
        if not opencode:
            st.warning("OpenCode ist nicht installiert: `npm install -g @opencode/cli`. Vorhandene Läufe kannst du trotzdem ansehen.")
        if not key:
            st.warning("Der OpenRouter-Key fehlt. Lege ihn links unter „Einrichtung“ ab.")
        if st.button("Agent starten", type="primary", disabled=not (opencode and key)):
            start_agent(run, WORK_PROMPT.format(run=run))
            st.rerun()
        return

    @st.fragment(run_every=3)
    def progress() -> None:
        trace = read_jsonl(run_dir / "trace.jsonl")
        queries = sum(1 for t in trace if t["command"].startswith("sql") and t["outcome"] == "ok")
        refused = sum(1 for t in trace if t["outcome"].startswith("refused"))
        parts = len(list(run_dir.glob("result*.json")))
        a, b, c = st.columns(3)
        a.metric("Abfragen mit Beleg", queries)
        b.metric("Vom Harness abgewiesen", refused)
        c.metric("Ergebnisdateien", parts)
        for t in trace[-5:]:
            st.caption(f"{t['ts'][11:19]} · {t['outcome'][:40]} · {t['command'][:140]}")
        if not agent_running(run_dir):
            harness("handover", run=run)
            st.rerun()

    st.markdown("### Der Agent arbeitet")
    st.caption("Jede Abfrage läuft über `harness.py sql`: maskierte Ausgabe, Beleg-ID, Protokoll. Die Seite aktualisiert sich selbst.")
    progress()
    with st.expander("Mitschrift des Agenten (agent.log)"):
        log = (run_dir / "agent.log").read_text(encoding="utf-8", errors="replace") if (run_dir / "agent.log").is_file() else ""
        st.code(log[-6000:] or "noch leer")


def result_card(r: dict) -> None:
    color = STATUS_COLOR.get(r["status"], "blue")
    with st.container(border=True):
        if r.get("question"):
            st.caption(f"{r['id']} · {r['question']}")
        else:
            st.caption(r["id"])
        st.markdown(f'<span class="dot" style="background:{DOT[color]}"></span><span class="answer">{html.escape(str(r["answer"]))}</span>', unsafe_allow_html=True)
        for p in r.get("problems", []):
            st.error(p)
        woher, wie = st.columns(2)
        with woher.expander("Woher?"):
            src = r.get("source", {})
            for label, field in (("Definition", "definition"), ("Datenquelle", "data"), ("Filter", "filters"), ("Zitat", "quote")):
                if src.get(field):
                    st.markdown(f"**{label}:** {src[field]}")
            refs = [("Belege", r.get("evidence")), ("Entscheidungen", r.get("knowledge_refs")), ("Annahmen", r.get("assumptions"))]
            for label, values in refs:
                if values:
                    st.markdown(f"**{label}:** " + ", ".join(map(str, values)))
        with wie.expander("Wie?"):
            for n, step in enumerate(r.get("how", []), 1):
                st.markdown(f"{n}. {step}")
            if not r.get("how"):
                st.caption("Kein Rechenweg angegeben.")
        for p in r.get("open_points", []):
            st.caption(f"Offener Punkt: {p}")


def section_handover(s: dict) -> None:
    h, run_dir = s["handover"], s["dir"]
    color = STATUS_COLOR.get(h["status"], "blue")
    summary = h["summary"]
    left, right = st.columns([3, 1])
    with left:
        st.markdown("### Handover")
        badge(color, h["status"])
        text = {"PASSED": "Alle Prüfungen bestanden.", "REVIEW": "Einzelne Ergebnisse brauchen einen Menschen, bevor sie verwendet werden.",
                "FAILED": "Diese Ergebnisse nicht verwenden. Siehe offene Punkte."}[h["status"]]
        st.write(f"{text} {summary['items']} Ergebnisse: {summary['verified']} geprüft, {summary['assumption']} geprüft unter einer offengelegten Annahme, {summary['problem']} mit Problem.")
    with right:
        if st.button("Prüfungen neu ausführen"):
            ok, out = harness("handover", run=s["run"])
            st.rerun()

    st.dataframe([{"Aufgabe": c["id"], "Was": c["task"], "Geliefert": f"{c['produced']} von {c['items']}", "Status": c["status"]} for c in h["criteria"]],
                 hide_index=True, use_container_width=True)

    for c in h["criteria"]:
        mine = [r for r in h["results"] if r["task"] == c["id"]]
        st.markdown(f"#### {c['id']} · {c['task']}")
        if not mine:
            st.warning("Nicht geliefert.")
        elif len(mine) > 25:
            show = st.radio("Anzeigen", ["alle", "problem", "assumption", "verified"], horizontal=True, key=f"flt_{s['run']}_{c['id']}", label_visibility="collapsed")
            rows = [r for r in mine if show == "alle" or r["status"] == show]
            st.dataframe([{"ID": r["id"], "Labels": ", ".join(map(str, r["labels"])), "Status": r["status"], "Flags": ", ".join(map(str, r["flags"])),
                           "Zitat": r["source"].get("quote", ""), "Offene Punkte": "; ".join(r["open_points"] + r["problems"])} for r in rows],
                         hide_index=True, use_container_width=True, height=360)
        else:
            for r in mine:
                result_card(r)

    if h["assumptions"]:
        st.markdown("#### Annahmen")
        for a in h["assumptions"]:
            st.markdown(f"**{a['id']}** · {a['text']}  \n<span style='color:#6b7280'>betrifft {', '.join(a['affects']) or 'alle Ergebnisse'} · ändern: als Entscheidung speichern und neuen Lauf starten</span>", unsafe_allow_html=True)
    if h["decisions_applied"]:
        st.markdown("#### Angewandte Entscheidungen")
        st.dataframe([{"ID": d["id"], "Schlüssel": d["key"], "Antwort": d.get("answer", ""), "Entschieden von": d.get("decided_by", ""),
                       "Datum": d.get("date", ""), "Verwendet in": ", ".join(d["used_by"]) or "Mission"} for d in h["decisions_applied"]],
                     hide_index=True, use_container_width=True)
    if h["open_points"]:
        st.markdown(f"#### Offene Punkte: {len(h['open_points'])}")
        st.dataframe([{"Art": p["kind"], "Bezug": p["ref"], "Was": p["text"]} for p in h["open_points"]], hide_index=True, use_container_width=True)

    st.markdown("#### Geprüft und nicht geprüft")
    for v in h["verified"]:
        st.markdown(f"{'✓' if v['ok'] else '✗'} **{v['check']}**  \n<span style='color:#6b7280'>{html.escape(v['detail'])}</span>", unsafe_allow_html=True)
    with st.expander("Nicht geprüft (Modellurteil oder außerhalb der Prüfungen)"):
        for n in h["not_verified"]:
            st.markdown(f"- {n}")

    with st.expander("Details & Export"):
        cost = h["details"]["cost"]
        a, b, c, d = st.columns(4)
        a.metric("Modellkosten", f"{cost['cost_usd']} USD" if cost.get("cost_usd") is not None else "nicht erfasst")
        b.metric("Abfragen", cost.get("sql_calls", 0))
        c.metric("Dauer", f"{cost.get('duration_s') or 0} s")
        d.metric("Modell", (cost.get("model") or "nicht erfasst").split("/")[-1])
        st.caption(f"Konfiguration: {h['details']['config']} (Version {h['details']['config_version']})")
        st.markdown("**Belege**")
        st.dataframe([{"ID": e["id"], "Zeilen": e["rows"], "Reproduziert": "ja" if e["reproduced"] else "NEIN", "SQL": " ".join(e["sql"].split())}
                      for e in h["details"]["evidence"]], hide_index=True, use_container_width=True)
        st.markdown("**Protokoll**")
        st.dataframe([{"Zeit": t["ts"][11:19], "Ergebnis": t["outcome"][:60], "Befehl": t["command"][:200]} for t in read_jsonl(run_dir / "trace.jsonl")],
                     hide_index=True, use_container_width=True, height=240)
        e1, e2, e3 = st.columns(3)
        e1.download_button("handover.md", (run_dir / "handover.md").read_text(encoding="utf-8"), file_name=f"{s['run']}-handover.md", mime="text/markdown")
        e2.download_button("handover.json", (run_dir / "handover.json").read_text(encoding="utf-8"), file_name=f"{s['run']}-handover.json", mime="application/json")
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(run_dir.iterdir()):
                if path.is_file() and path.name not in ("agent.pid",):
                    bundle.write(path, f"{s['run']}/{path.name}")
        e3.download_button("Audit-Bundle (zip)", buffer.getvalue(), file_name=f"{s['run']}-audit.zip", mime="application/zip")


# ---------------------------------------------------------------- pages

def page_run(name: str) -> None:
    cases = usecases()
    st.markdown("### Was der Harness für jeden Lauf tut")
    for row in (FEATURES[:3], FEATURES[3:]):
        for col, (icon, title, benefit) in zip(st.columns(3, gap="small"), row):
            with col.container(border=True):
                st.markdown(f"<div class='feature-icon'>{icon}</div><strong>{html.escape(title)}</strong>", unsafe_allow_html=True)
                st.caption(benefit)

    st.markdown("## Mission")
    a, b, c = st.columns([2, 1, 3])
    usecase = a.selectbox("Use Case", list(cases), format_func=lambda u: f"{u} · {cases[u]}")
    b.markdown("<div style='height:1.75rem'></div>", unsafe_allow_html=True)
    if b.button("Neue Mission starten", type="primary"):
        ok, out = harness("mission", "draft", usecase)
        if ok:
            st.session_state["run"] = (RUNS / ".current").read_text().strip()
            st.rerun()
        st.error(out[-600:])
    existing = runs()
    if not existing:
        with st.container(border=True):
            badge("blue", "BEREIT")
            st.write("Wähle einen Use Case und starte eine Mission.")
        return
    current = st.session_state.get("run") if st.session_state.get("run") in existing else existing[0]
    run = c.selectbox("Lauf", existing, index=existing.index(current))
    st.session_state["run"] = run

    s = run_state(run)
    phase_label = {"questions": ("yellow", "RÜCKFRAGEN OFFEN"), "confirm": ("yellow", "WARTET AUF BESTÄTIGUNG"), "ready": ("blue", "BESTÄTIGT"),
                   "running": ("blue", "AGENT LÄUFT"), "done": (STATUS_COLOR.get((s["handover"] or {}).get("status"), "blue"), (s["handover"] or {}).get("status", "FERTIG"))}[s["phase"]]
    badge(*phase_label)
    stepper(s)
    st.write("")

    if s["phase"] in ("questions", "confirm"):
        section_mission(s)
        section_traps(s)
        section_questions(s, name)
        if s["phase"] == "confirm":
            section_confirm(s, name)
    elif s["phase"] in ("ready", "running"):
        section_run(s)
        section_traps(s)
        section_questions(s, name)
    else:
        section_handover(s)
        section_traps(s)
        with st.expander("Mission"):
            section_mission(s)


def page_flow() -> None:
    st.markdown("## Der Ablauf")
    run = st.session_state.get("run") or (runs() or [None])[0]
    s = run_state(run) if run else None
    status = step_status(s) if s else {}
    if s:
        st.progress(sum(v == "done" for v in status.values()) / 8, text=f"Lauf {run}: {sum(v == 'done' for v in status.values())} von 8 Schritten abgeschlossen")
    else:
        st.caption("Starte zuerst eine Mission.")
    icons = {"done": "✓", "you": "?", "run": "…", "wait": "○"}
    labels = {"done": "fertig", "you": "braucht dich", "run": "läuft", "wait": "wartet"}
    for n, (title, what, why) in STEPS.items():
        state = status.get(n, "wait")
        with st.expander(f"{icons[state]}  {n}. {title} · {labels[state]}", expanded=state == "you"):
            st.write(f"**Was passiert:** {what}")
            st.write(f"**Warum:** {why}")
            if not s:
                continue
            h = s["handover"] or {}
            if n == 1:
                st.caption(f"{len(s['mission'].get('tasks', []))} Aufgaben, Status der Mission: {s['mission'].get('status')}")
            elif n == 2:
                st.caption(f"{sum(q['status'] == 'decided' for q in s['questions'])} frühere Entscheidungen angewandt")
            elif n == 3:
                st.caption(f"{len(s['open'])} offen, {sum(q['status'] == 'decided' for q in s['questions'])} entschieden, {sum(q['status'] == 'assumption' for q in s['questions'])} Annahmen")
            elif n == 4:
                st.caption(f"{sum(1 for f in s['findings'] if f.get('phase') == 'profile')} Befunde vor dem Start des Agenten")
            elif n == 5:
                st.caption(f"{len(read_jsonl(s['dir'] / 'evidence.jsonl'))} Abfragen mit Beleg-ID")
            elif n == 6 and h:
                for v in h["verified"]:
                    st.caption(f"{'✓' if v['ok'] else '✗'} {v['check']}: {v['detail']}")
            elif n == 7 and h:
                st.caption(f"Status {h['status']}, {len(h['open_points'])} offene Punkte")
            elif n == 8:
                st.caption(f"{len(h.get('new_decisions', []))} neue Entscheidungen in diesem Lauf gespeichert")


def page_knowledge(name: str) -> None:
    st.markdown("## Wissen")
    st.caption("`knowledge/decisions.md`: eine Entscheidung je unklarem Punkt, mit Schlüssel, Begründung und Quelle. Nur bestätigte Einträge werden angewandt.")
    entries = knowledge.load("decisions") + knowledge.load("learnings")
    if not entries:
        st.info("Noch keine Entscheidungen. Der erste Lauf stellt alle offenen Fragen.")
        return
    for e in [e for e in entries if e.get("status") == "proposed"]:
        with st.container(border=True):
            badge("yellow", "VORSCHLAG")
            st.markdown(f"**{e['id']} · {e['key']}**  \n{e.get('question', '')}  \n→ {e.get('answer', '')}  \n<span style='color:#6b7280'>{html.escape(e.get('reason', ''))}</span>", unsafe_allow_html=True)
            if st.button("Bestätigen", key=f"confirm_{e['id']}", disabled=not name):
                ok, out = harness("knowledge", "confirm", e["id"], "--decided-by", name)
                (st.success if ok else st.error)(out.splitlines()[0])
                st.rerun()
    st.dataframe([{"ID": e["id"], "Schlüssel": e["key"], "Antwort": e.get("answer", ""), "Begründung": e.get("reason", ""), "Quelle": e.get("source", ""),
                   "Von": e.get("decided_by", ""), "Datum": e.get("date", ""), "Status": e.get("status", ""), "Lauf": e.get("run", "")}
                  for e in entries if e.get("status") != "proposed"], hide_index=True, use_container_width=True)


# ---------------------------------------------------------------- app

st.set_page_config(page_title="Agent Harness", page_icon="A", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)
st.markdown('<div class="eyebrow">AGENT OPERATING LAYER</div>', unsafe_allow_html=True)
st.title("Agent Harness")
st.markdown('<div class="subtitle">Gleicher Kern. Jeder Use Case. Nachvollziehbare Ergebnisse.</div>', unsafe_allow_html=True)

with st.sidebar:
    page = st.radio("Ansicht", ["Mission", "Ablauf", "Wissen"])
    user = st.text_input("Dein Name", key="user", help="Steht als Entscheider und Bestätigender in Wissen und Mission.").strip()
    with st.expander("Einrichtung", expanded=False):
        has_opencode = bool(shutil.which("opencode"))
        has_key = bool(env_with_key().get("OPENROUTER_API_KEY"))
        st.markdown(f"{'✓' if has_opencode else '✗'} OpenCode installiert")
        st.markdown(f"{'✓' if has_key else '✗'} OpenRouter-Key vorhanden")
        if not has_opencode:
            st.caption("`npm install -g @opencode/cli`")
        if not has_key:
            new_key = st.text_input("OpenRouter-Key", type="password", help="Wird nur lokal in .env gespeichert (steht in .gitignore).")
            if st.button("In .env speichern", disabled=not new_key.startswith("sk-or-")):
                fd = os.open(ROOT / ".env", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                os.write(fd, f"OPENROUTER_API_KEY={new_key}\n".encode())
                os.close(fd)
                st.rerun()
        st.caption("Ohne OpenCode und Key lassen sich vorhandene Läufe ansehen, aber keine neuen ausführen.")

if page == "Mission":
    page_run(user)
elif page == "Ablauf":
    page_flow()
else:
    page_knowledge(user)
