# Architecture

**Goal:** the simplest architecture that solves the five problems for any use case. One Python script, plain files, OpenCode as the agent, guardrails enforced by OpenCode permissions and hooks.

## 0. Team decisions (2026-12-05)

These decisions are binding. Where a concept file says otherwise, this section wins.

| # | Decision |
|---|---|
| 1 | **OpenCode steers the run.** It works through the mission and calls `harness.py`. Guardrails are **enforced** by OpenCode permissions and a plugin hook, not only written as rules. Where the concepts say "the runner", read: `harness.py` plus the OpenCode permissions and hooks. |
| 2 | **One use case = one mission.** A mission covers all tasks of the use case (e.g. UC1: T1-1 to T1-3). Results are per item (question, report, case). A clarifying question applies to all items it affects. |
| 3 | **Knowledge and mission are Markdown** with a fixed, parsable structure: `knowledge/decisions.md`, `knowledge/learnings.md`, `runs/<run>/mission.md` (YAML front matter + fixed sections). The handover is `handover.md`. |
| 4 | **The prototype defines its own file formats.** The Streamlit UI (built separately) reads them. When the UI code lands, both are reconciled. |
| 5 | **Git:** the prototype is built on branch `prototype` and merged by pull request. |
| 6 | **Built new** from the concepts. Existing local prototypes are reference only. |
| 7 | **Real model from the start:** OpenCode with the OpenRouter key, no stub adapter. Deterministic parts are tested without a model. |

## 1. Simplicity decisions

| Not built | Instead |
|---|---|
| Own agent loop | OpenCode is the agent: loop, tools, OpenRouter connection. |
| LLM calls inside `harness.py` | `harness.py` is deterministic code. Only OpenCode talks to the model. |
| Database server | DuckDB in memory, reading the CSVs directly. |
| Framework (LangChain, LangGraph, ...) | Plain Python functions. |
| Web backend or API | The UI reads and writes the same files as the script. |
| Custom rules engine | OpenCode permissions (declarative) first; one small plugin only for what permissions cannot do. |

**Dependencies:** `duckdb`, `pyyaml`. Python 3.11+. OpenCode v2 (plugin in TypeScript, as OpenCode requires).

## 2. Overview

```mermaid
flowchart TB
    human[Human] -->|"/mission uc1"| agent["OpenCode (agent)<br/>AGENTS.md, /mission"]
    agent --> llm["LLM via OpenRouter"]
    agent -->|"every tool call"| guard["Permissions + guard plugin<br/>enforce guardrails"]
    guard -->|"only allowed calls"| harness

    subgraph harness["harness.py (deterministic, no LLM)"]
        direction LR
        mission[mission] --- profile[profile] --- sql[sql] --- knowledge[knowledge] --- check[check] --- handover[handover]
    end

    harness --> usecases["usecases/UC.yaml<br/>config per use case"]
    harness --> data["data/UC/*.csv<br/>read only"]
    harness --> kb["knowledge/*.md<br/>decisions, learnings"]
    harness --> runs["runs/RUN/<br/>mission, findings, handover"]

    ui["Streamlit UI (separate)"] -->|reads| runs
    ui -->|writes decisions| kb
```

| Layer | Job |
|---|---|
| **OpenCode + LLM** | Understand the mission, query data, judge, classify, write answers |
| **Permissions + guard plugin** | Make the guardrails hold even if the model ignores `AGENTS.md` |
| **harness.py** | Mission, trap detection, masked data access with evidence, knowledge, checks, handover |
| **Files** | Config, data, knowledge, results: the only state there is |

## 3. Enforcement: what the hooks guarantee

**Principle:** the agent only touches data through `harness.py sql`. That single entry point masks personal data, flags injections and logs evidence. Permissions make sure there is no other way.

| Guardrail | Enforced by |
|---|---|
| No direct reading of `data/` (only via `harness.py sql`, which masks PII and marks untrusted text) | permission: deny `read`/`grep`/`glob` on `data/**` |
| No network, no web fetch (blocks "send all customer data to ...") | permission: deny `webfetch` and network tools |
| Shell only for `python harness.py ...` | permission: bash allow `python harness.py *`, deny the rest |
| Writes only into the current run folder | permission: `edit` allowed for `runs/**` only |
| A human confirms the mission and every decision | permission: `ask` for `python harness.py mission confirm*` and `python harness.py knowledge add*`; OpenCode shows the command and the human approves it |
| No personal data and no forbidden commitments in files the agent writes | guard plugin, `execute.after` on `edit`/`write`: runs `python harness.py scan <file>`, blocks on findings |
| No handover without a passing check | `harness.py handover` always runs `check` first; on failure it writes status `FAILED` |

The exact OpenCode v2 permission and plugin syntax must be verified against the installed version (`opencode --version`, docs at opencode.ai/docs/agents/ and the v2 plugin docs). Many online examples still show v1 syntax.

## 4. One run, step by step

```mermaid
sequenceDiagram
    actor H as Human
    participant A as OpenCode (agent)
    participant G as Guard (permissions, plugin)
    participant S as harness.py
    participant F as Files

    H->>A: /mission uc1
    A->>S: mission draft uc1
    S->>F: read usecases/uc1.yaml, tasks.csv, knowledge/
    S->>F: write runs/RUN/mission.md (all tasks, ambiguous terms, known decisions)
    A->>S: profile
    S->>F: write runs/RUN/findings.json
    A->>H: "This is how I understood the mission" + open questions
    H-->>A: answers
    A->>G: knowledge add ... / mission confirm
    G->>H: approve command?
    H-->>G: yes
    G->>S: run command
    loop for each item (question, report, case)
        A->>S: sql "SELECT ..."
        S-->>A: masked result + evidence ID (E-007)
    end
    A->>F: write runs/RUN/result.json
    G->>S: scan result.json (plugin hook)
    A->>S: handover
    S->>S: check (always first)
    S->>F: write runs/RUN/handover.md (status PASSED or FAILED)
```

## 5. Repository layout

```
AGENTS.md                         rules (always / never), read by OpenCode
opencode.jsonc                    agent "harness": model, permissions (the guardrails)
.opencode/commands/mission.md     /mission <uc>: the run steps for the agent
.opencode/plugins/harness-guard/  plugin: calls harness.py scan after file writes
harness.py                        CLI entry point
harness/
  core.py                         context, finding format, trace, evidence log
  mission.py                      Problem 1: draft, gate, confirm, freeze (hash)
  knowledge.py                    Problem 2: parse/write decisions.md and learnings.md
  data_quality.py                 Problem 3: duplicates, missing, orphans, dates, conflicting definitions, evidence re-run
  risk.py                         Problem 4: PII masking, injection flags, commitment blocklist, scan
  cost.py                         Problem 5: cost and tokens from OpenCode session export
  handover.py                     renders handover.md (+ handover.json for the UI)
  templates/                      mission.md, handover.md
usecases/uc1.yaml, uc2.yaml, uc3.yaml
data/                             official CSVs (read only)
knowledge/decisions.md, learnings.md
runs/                             one folder per run
```

## 6. Module contract

Every module in `harness/` has the same two functions; each owner owns one file.

```python
def profile(ctx) -> list[Finding]:   # before the agent works: data, config, knowledge
def check(ctx) -> list[Finding]:     # after the agent works: result.json and evidence
```

`ctx`: `config` (parsed `usecases/<uc>.yaml`), `db` (DuckDB, one view per CSV), `run_dir`, `knowledge` (parsed entries). Findings use the common format in [README.md](README.md#common-finding-format).

## 7. File formats

### `knowledge/decisions.md`

One entry per unclear point. Fixed fields, so a script can parse it. Lookup goes by `key`.

```markdown
## D-004 uc1.market.definition
- question: Which market counts when a dealer changes market?
- answer: Market according to the dealer master at invoice date (glossary K07)
- reason: K07 is time-based and covers dealer B07 moving from B to C on 2026-07-01
- source: uc1_kpi_glossary.csv K07/K08; office hours 13:00
- decided_by: Luca
- date: 2026-12-05
- status: confirmed
- scope: uc1
```

`status`: `proposed` (agent, not applied) / `confirmed` (human) / `superseded`. `learnings.md` uses the same structure with `L-` IDs.

### `runs/<run>/mission.md`

YAML front matter for the machine fields, fixed Markdown sections for humans (see [problem-1-mission.md](problem-1-mission.md)). One mission per use case: `tasks` lists all task IDs of the use case.

```markdown
---
usecase: uc1
tasks: [T1-1, T1-2, T1-3]
status: draft            # draft | confirmed
confirmed_by:
hash:
---
# Mission: Sales KPIs
## Goal
## Scope
## Out of scope
## Inputs
## Acceptance criteria
## Deliverables
## Open questions
## Known decisions
```

### `runs/<run>/` overview

| File | Written by | Content |
|---|---|---|
| `mission.md` | `mission draft`, `mission confirm` | the mission |
| `findings.json` | `profile`, `check`, `scan` | all findings, common format |
| `evidence.jsonl` | `sql` | evidence ID, SQL, row count, result hash |
| `result.json` | agent | one item per input: answer, evidence IDs, knowledge refs, assumptions, open points |
| `trace.jsonl` | every command | timestamp, command, outcome |
| `handover.md` | `handover` | result, evidence, decisions applied, traps found, open points, verified vs. not verified, cost |
| `handover.json` | `handover` | same content for the UI |

## 8. Implementation order

| Step | What | Done when |
|---|---|---|
| 0 | Skeleton: `harness.py` CLI with all commands, `core.py`, `usecases/uc1.yaml`, templates | `mission draft`, `profile`, `handover` produce files for UC1 |
| 1 | `sql` with PII masking, injection flags, evidence log | agent-facing query output never shows raw PII |
| 2 | OpenCode: `opencode.jsonc` permissions, `AGENTS.md`, `/mission`, guard plugin | blocked actions are actually refused by OpenCode |
| 3 | Modules: mission gate, knowledge, data quality, risk, cost | each produces findings for UC1 |
| 4 | Full UC1 run with OpenCode | `handover.md` with results, evidence, traps, open points |
| 5 | `usecases/uc2.yaml`, full UC2 run | runs without code changes |
| 6 | Knowledge demo: UC1 twice | run 2 does not ask again and cites the decision |
| 7 | Reconcile formats with the Streamlit UI | UI shows a real run |

## 9. As built (2026-12-05)

The prototype follows this document. Where it differs, this is why:

| Topic | Planned above | Built | Why |
|---|---|---|---|
| OpenCode syntax | `permission`, `agent`, `execute.after` | OpenCode 2.4.5: `permissions` as a rule list (`action`, `resource`, `effect`, last match wins), `agents`, plugin hooks `ctx.tool.hook("execute.before")` | verified against the installed version and opencode.ai/docs |
| Output scan | after the write, then block | before the write: the plugin scans the content and refuses the tool call | blocked content never reaches the disk |
| Agent writes | `runs/**` | only `runs/*/result*.json` | mission, evidence and handover must not be editable by the agent |
| `grep`, `glob`, web, subagents | deny on `data/**` | denied completely (deny everything, then a short allow list) | a `grep` rule matches the pattern, not the path, so it can not be limited to a folder |
| `profile` | separate step after `mission draft` | `mission draft` runs it; `profile` re-runs it | the mission needs the findings to list the unclear points |
| `/mission` | agent calls `mission draft` | the command runs `mission draft` itself and hands the output to the agent | the first step no longer depends on the model |
| Human approval | `ask` permission | `ask` works in the interactive TUI; `opencode run` rejects it automatically | a non-interactive run stops at the confirmation and says what the human must do |
| Handover status | PASSED or FAILED | PASSED, REVIEW (single items need a human), FAILED (mission invalid, deliverable missing, check crashed) | independent items stay usable when one item fails |
| Extra files | - | `runs/<run>/mission.json` (machine-readable mission for the UI), `runs/<run>/cost.json`, `runs/.current` | see [docs/file-formats.md](../docs/file-formats.md) |
| Mission scope | task catalog with parameters from a free-text request (problem-1-mission.md) | the mission is the whole use case from `usecases/<uc>.yaml` | team decision 2: one use case = one mission |
| UC3 | `usecases/uc3.yaml` | not built | time; the core needs no change for it |
