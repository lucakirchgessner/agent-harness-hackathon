# Installation guide for an LLM agent

This file is written for a coding agent (Claude Code, Codex, OpenCode, Cursor and similar) that installs
and starts the Agent Harness for a human. A human can follow the same steps by hand.

To use it, give your agent this prompt:

```text
Clone https://github.com/lucakirchgessner/agent-harness-hackathon, read INSTALL.md in the repository root
and follow it step by step. Stop and ask me where the guide says to ask the human.
```

## Rules for the agent

- Run the steps in order. After each step, compare the output with "Expected". Continue only if it matches.
- Ask the human before step 5 (a global install) and in step 6 (the API key). Do not skip these questions.
- Never print, log, commit or paste the OpenRouter key. Never read `.env` back to the human.
- Do not change anything in `data/`, `usecases/`, `harness/` or `opencode.jsonc` during installation.
- When the harness or OpenCode refuses an action with "Permission denied" or "refused", that is a guardrail
  working as designed. Do not work around it.
- If a step fails, look it up under "Troubleshooting" at the end. If it is not listed, stop and report the
  exact command and its output to the human.

## What gets installed

| Part | Where | Needed for |
|---|---|---|
| Python packages `duckdb`, `pyyaml`, `streamlit` | `.venv/` inside the repository | everything |
| OpenCode V2 (`@opencode/cli`) | global npm package | starting new runs with a model |
| OpenRouter API key | `.env` in the repository root (ignored by Git) | starting new runs with a model |

Without OpenCode and a key the UI still starts and shows the three example runs in `runs/`.

## Step 1: check the prerequisites

```bash
python3 --version
```

```bash
git --version
```

```bash
node --version && npm --version
```

Expected: Python 3.10 or newer, any Git, Node 18 or newer with npm. Node is only needed for step 5.
If Python is older than 3.10, stop and ask the human to install a newer Python.

## Step 2: get the code

```bash
git clone https://github.com/lucakirchgessner/agent-harness-hackathon.git
```

```bash
cd agent-harness-hackathon && (git checkout prototype 2>/dev/null || true) && git branch --show-current
```

Expected: the folder exists and the current branch is `prototype`, or `main` if the prototype branch was
already merged and removed. The file `harness.py` must exist in the repository root:

```bash
ls harness.py frontend/app.py start-ui.sh
```

All later commands run in this folder.

## Step 3: create the Python environment

macOS and Linux:

```bash
python3 -m venv .venv && .venv/bin/python -m pip install --quiet -r requirements.txt -r frontend/requirements.txt
```

Windows (PowerShell or cmd):

```text
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install --quiet -r requirements.txt -r frontend\requirements.txt
```

Check:

```bash
.venv/bin/python -c "import duckdb, yaml, streamlit; print('ok', duckdb.__version__, streamlit.__version__)"
```

Expected: a line starting with `ok`. The versions depend on the Python version (tested: Python 3.10 with
duckdb 1.5 and streamlit 1.65, Python 3.12 with duckdb 2.0 and streamlit 1.68).

## Step 4: verify the harness without a model

```bash
.venv/bin/python -m unittest discover tests
```

Expected: the last line is `OK` (18 tests, about 30 seconds). These tests need no model, no key and no
network. They use temporary folders and do not touch the repository.

Then draft one mission to see the harness work (also without a model, in a temporary folder):

```bash
HARNESS_RUNS_DIR="$(mktemp -d)" HARNESS_KNOWLEDGE_DIR="$(mktemp -d)" python3 harness.py mission draft uc1 | tail -8
```

Expected: a list of findings and a line starting with `NEXT: show the human this mission.`

## Step 5: install OpenCode (ask the human first)

This installs a global npm package. Ask the human: "May I install OpenCode globally with npm?"
Only after a yes:

```bash
npm install -g @opencode/cli
```

```bash
opencode --version
```

Expected: `opencode v2.` followed by a version number. The harness was built and tested with 2.4.5.
Version 1.x (npm package `opencode-ai`) does not work: its configuration syntax is different.

## Step 6: the OpenRouter key (the human does this)

Do not ask the human to paste the key into the chat. Tell them to do one of these two things themselves:

- start the UI (step 7), open "Einstellungen" in the sidebar and enter the key there, or
- create the file `.env` in the repository root with exactly one line: `OPENROUTER_API_KEY=sk-or-...`

The file must be plain text, not RTF or a document format. Check without showing the key:

```bash
test -f .env && grep -c '^OPENROUTER_API_KEY=sk-or-' .env
```

Expected: `1`. The file is ignored by Git (`git check-ignore .env` prints `.env`).

## Step 7: start the UI

Start it in the background, without opening a browser from the script:

```bash
HARNESS_UI_NO_BROWSER=1 ./start-ui.sh > /tmp/harness-ui.log 2>&1 &
```

Wait until it answers (up to a minute on the first start):

```bash
for i in $(seq 1 30); do curl -s http://localhost:8501/_stcore/health && break; sleep 2; done
```

Expected: `ok`. Then tell the human to open http://localhost:8501 .

A human who starts it by hand uses `./start-ui.sh` (macOS, Linux), double-clicks `Start Harness.command`
(macOS; the first time: right-click, Open) or double-clicks `start-ui.bat` (Windows, not tested).

## Step 8: tell the human how to do a first run

Report this to the human:

1. Open http://localhost:8501 and enter your name in the sidebar.
2. Choose the data folder `data/UC1_sales_kpis` and type a question, for example
   `How many vans did Market A sell in Q3 2026?`, or click "Alle Aufgaben von uc1 ausführen".
3. Answer the questions the harness asks. Each answer is stored in `knowledge/decisions.md` and is not asked again.
4. Click "Bestätigen und ausführen". The agent works for one to eight minutes. The panel on the right shows
   where the harness is and what the run has used so far.
5. Read the answers. The icon behind each answer opens its sources and the decision it rests on.

The same run without the UI, in the OpenCode chat:

```bash
./start.sh
```

and then type `/mission uc1`.

## Done when

- [ ] `.venv/bin/python -m unittest discover tests` ends with `OK`
- [ ] `opencode --version` prints a 2.x version (only needed for new runs)
- [ ] `.env` contains the key (only needed for new runs)
- [ ] `curl -s http://localhost:8501/_stcore/health` prints `ok`
- [ ] the human was told to open http://localhost:8501

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `Port 8501 is already in use` | another Streamlit runs | `HARNESS_UI_PORT=8502 ./start-ui.sh` and use that port |
| `No module named duckdb` when calling `python3 harness.py` | `.venv` is missing | repeat step 3; `harness.py` switches to `.venv` on its own once it exists |
| `python3 -m venv` fails | Python without venv module (some Linux) | install `python3-venv`, or use `uv venv .venv && uv pip install --python .venv/bin/python -r requirements.txt -r frontend/requirements.txt` |
| `opencode: command not found` after step 5 | npm's global bin folder is not on the PATH | add the folder printed by `npm prefix -g` plus `/bin` to the PATH |
| The UI shows OpenCode as not installed under "Einstellungen" | the UI was started before OpenCode was installed, or with another PATH | stop the UI and start it again from a shell where `opencode --version` works |
| The agent stops with "This non-interactive run cannot ask the user for permission" | `mission confirm` and `knowledge add` need a human | confirm in the UI, or run the printed command yourself |
| The agent reports "Permission denied: shell" or "read" | a guardrail from `opencode.jsonc` | nothing to fix: the agent may only call `python3 harness.py ...` |
| "The mission is not confirmed" on `harness.py sql` | no query works before a human confirmed the mission | answer the open questions, then confirm |
| macOS refuses to open `Start Harness.command` | file downloaded from the internet | right-click the file, choose Open, confirm once |
| Model errors or no answer from the model | key missing, wrong or without credit | check step 6; the model is set in `opencode.jsonc` under `model` |

## Where to read on

- [docs/overview.md](docs/overview.md): the harness in five minutes
- [docs/architecture.svg](docs/architecture.svg): the architecture in one picture
- [docs/file-formats.md](docs/file-formats.md): every file the harness reads and writes
- [AGENTS.md](AGENTS.md): the rules the agent inside the harness works under
