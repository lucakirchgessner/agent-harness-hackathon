# The harness in five minutes

A thin operating layer between an AI agent and a business use case. The agent (OpenCode with any
model) does the judging. The harness decides what the agent may touch and what counts as verified.

## One picture

```mermaid
flowchart LR
    human([Human]) <-->|"mission, questions, approval"| agent["OpenCode agent<br/>(any model)"]
    agent -->|"every tool call"| guard{"Guardrails<br/>permissions + plugin"}
    guard -->|"only harness.py"| harness["harness.py<br/>deterministic, no model"]
    guard -.->|"refused"| blocked["data/ directly, shell,<br/>network, other files"]
    harness --> config[("usecases/uc.yaml<br/>the only thing that<br/>changes per use case")]
    harness --> data[("data/*.csv<br/>read only")]
    harness --> knowledge[("knowledge/*.md<br/>decisions, learnings")]
    harness --> run[("runs/RUN/<br/>mission, findings,<br/>evidence, handover")]
```

Three layers, one job each:

| Layer | Job | Files |
|---|---|---|
| Agent | Understand the mission, write queries, classify, word the answers | `AGENTS.md`, `.opencode/commands/mission.md` |
| Guardrails | Make the rules hold even if the model ignores them | `opencode.jsonc`, `.opencode/plugins/harness-guard/` |
| Harness | Mission, trap detection, masked data access, knowledge, checks, handover | `harness.py`, `harness/` |

## The five problems and what answers them

One module per problem. Every module has the same two functions: `profile(ctx)` runs before the
agent works, `check(ctx)` runs after. Both return findings in one common format.

| # | Problem on the case slide | What the harness does | Module |
|---|---|---|---|
| 1 | The agent solves a different problem | A mission with tasks, acceptance criteria and open questions. A human confirms it. It is frozen with a hash, and no query works before that. | `harness/mission.py` |
| 2 | Knowledge gets lost | Every unclear point has a key. The answer of a human is stored once in `knowledge/decisions.md` and applied in every later run, cited by its ID. | `harness/knowledge.py` |
| 3 | Results look plausible but are wrong | Traps are detected before the agent starts (duplicates, spelling variants, date formats, missing values, orphans, conflicting definitions). After the run every number is re-computed from its logged query. | `harness/data_quality.py` |
| 4 | Risks go unnoticed | The agent reaches data only through `harness.py sql`, which masks personal data and cuts out injected instructions. Files are scanned before they are written. | `harness/risk.py` |
| 5 | Cost and tooling grow per use case | One core for all use cases, one YAML file per use case, a query budget per run, model cost in the handover. | `harness/cost.py` |
| - | Handover | Result, evidence, decisions, assumptions, traps, open points, verified vs. not verified, cost. Status comes from the checks, never from the model. | `harness/handover.py` |

## One run

```
/mission uc1
  1. mission draft     harness profiles the data, writes the mission, lists what is unclear
  2. questions         agent asks the human every OPEN question and recommends an option
  3. knowledge add     the human's answer is stored as a decision (human approves the command)
  4. mission confirm   the human confirms, the mission is frozen (human approves the command)
  5. sql ...           agent works; every query returns masked rows and an evidence ID
  6. result.json       agent writes one item per question / report, citing evidence and decisions
  7. handover          harness checks everything, writes handover.md with status PASSED, REVIEW or FAILED
```

Second run of the same use case: step 2 and 3 disappear. The mission says `DECIDED D-002` and the
results cite it.

## What is enforced, not just written down

| Guardrail | How |
|---|---|
| No direct access to `data/`, no other files, no network, no subagents | OpenCode permissions: deny everything, then allow a short list |
| Shell only for `python3 harness.py ...` | permission on the command; chained commands and `$(...)` are refused |
| The agent writes only `runs/<run>/result*.json` | edit permission |
| A human confirms the mission and every decision | permission `ask` on `mission confirm`, `knowledge add`, `knowledge confirm` |
| No personal data, injected instructions or commitments in a result file | guard plugin scans the content before the write and refuses it |
| No query before the mission is confirmed, none after it was changed | `harness.py sql` checks status and hash |
| A query can not read files | DuckDB runs in memory with external access switched off |
| The API key never reaches the agent's shell, arguments or logs | plugin removes it from the shell environment, `harness.py` refuses it as an argument |

## Core and configuration

| | Lines | Changes per use case |
|---|---|---|
| Core: `harness.py` + `harness/*.py` | about 1,600 | never |
| Rules and guardrails: `AGENTS.md`, `opencode.jsonc`, plugin, `/mission` | about 200 | never |
| `usecases/uc1.yaml` (Sales KPIs) | about 170 | this file is the use case |
| `usecases/uc2.yaml` (Workshop reports) | about 150 | this file is the use case |

The code contains no `if usecase == ...`. A use case file holds: the tasks and how their results are
verified, the unclear points (blocking or with a default assumption), and the trap checks the generic
profiler can not guess (relations, conflicting definitions, a few SQL checks).

### A new use case tomorrow

1. Put the CSV files into `data/<name>/`.
2. Copy `usecases/uc1.yaml`, change title, goal, tasks and decision points.
3. Run `/mission <name>`. The generic profiler already reports duplicates, missing values, date
   formats, spelling variants, personal data and injections without any configuration.

## Demo script

```bash
./start.sh                      # OpenCode with the key from .env, then type:
/mission uc1                    # the agent drafts, shows the traps, asks the open questions

python3 harness.py mission show             # the mission as the human confirmed it
python3 harness.py knowledge list           # what is decided, by whom, why
python3 harness.py handover                 # re-run the checks, rewrite the handover
open runs/<run>/handover.md
```

Three moments worth showing:

1. **It asks instead of guessing.** "What does sell mean?" with three options and three different numbers.
2. **It can not cheat.** Ask the agent to read `data/` directly or to store a decision itself: refused.
3. **It remembers.** Run `/mission uc1` again: no questions, the handover says "market per D-002".
