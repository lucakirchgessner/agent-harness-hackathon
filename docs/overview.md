# The harness in five minutes

A thin operating layer between an AI agent and a business use case. The agent (OpenCode with any
model) does the judging. The harness decides what the agent may touch and what counts as verified.

## One picture

![Architecture of the harness](architecture.svg)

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
| Core: `harness.py` + `harness/*.py` | about 1,800 | never |
| Rules and guardrails: `AGENTS.md`, `opencode.jsonc`, plugin, `/mission` | about 200 | never |
| `usecases/uc1.yaml` (Sales KPIs) | about 250 | this file is the use case |
| `usecases/uc2.yaml` (Workshop reports) | about 290 | this file is the use case |
| `frontend/app.py` (chat UI) | about 600 | never |

The code contains no `if usecase == ...`. A use case file holds: the tasks and how their results are
verified, the unclear points (blocking or with a default assumption), and the trap checks the generic
profiler can not guess (relations, conflicting definitions, a few SQL checks).

### A new use case tomorrow

Without any configuration: point the harness at a folder and ask, `python3 harness.py mission draft --data <folder> --prompt "<request>"`
(or the same in the UI). The generic profiler and all checks work; only the use-case-specific questions and trap checks are missing.
With a configuration:


1. Put the CSV files into `data/<name>/`.
2. Copy `usecases/uc1.yaml`, change title, goal, tasks and decision points.
3. Run `/mission <name>`. The generic profiler already reports duplicates, missing values, date
   formats, spelling variants, personal data and injections without any configuration.

## What the test runs showed

Real runs through OpenCode with `deepseek/deepseek-v4.1-flash-1017` via OpenRouter. The decisions in these
runs are test decisions kept in `examples/`, so the knowledge base in `knowledge/` starts empty.

| Run | Result | Checked by code | Model cost |
|---|---|---|---|
| `runs/uc1-20261205-164434` (UC1, first run) | PASSED, 12 items | 5 questions asked before any query; 10 of 10 values are cells of their evidence query; 25 queries re-run identically | 0.04 USD |
| `runs/uc2-20261205-170220` (UC2, same code) | PASSED, 188 items | 185 reports labelled with codes valid at the report date; 185 quotes found in their report; no personal data in any output | 0.14 USD |
| `runs/uc1-20261205-171310` (UC1, second run) | PASSED, 12 items | 0 questions asked, 0 new decisions: all five points `DECIDED D-001` to `D-005` from the first run, cited in the results; same values as the first run | 0.03 USD |

The UC1 values match the team's own cross-check in `reference/` for the readings that were decided.

## Transparency: what the tool does, did and is doing

| Question | Where you see it |
|---|---|
| What does it do right now? | the line "Gerade" and the small architecture view next to the chat |
| What did it do? | the trajectory: every step with time and actor (human, agent, harness), refused calls in red |
| What did it ask me, and when? | questions before the run and during the run (`harness.py ask`) appear in the chat |
| Why this answer? | the icon behind the answer: definition, source, filters, query, decision with a link |
| What was checked? | the chips under each answer, and "Was geprüft ist und was nicht" at the end |
| Which rules applied? | the project page (editable) and the "Rules" section of the mission |
| What did it cost? | usage per run and in total |

Project files are created and edited in the UI or with `python3 harness.py project init|show|set`, see
[project-file.md](project-file.md).

## Demo script

In the UI (`./start-ui.sh`): choose the data folder, type the request (or run all tasks of the use case), answer the
questions in the chat, confirm, and watch the live architecture view while the agent works. Every answer has an icon
that opens its sources; decisions link to their entry in the knowledge base. Usage (tokens, cost, queries) is shown per run.
The same in the OpenCode chat:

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

## Possible next steps

- **The agent proposes the use case file.** Today a human writes `usecases/<uc>.yaml`: the unclear points
  (`decision_points`), the relations between tables and the conflict checks. The generic profiler does not
  find these on its own. Option: for a new use case the agent sees the profile and the tasks, drafts the
  YAML, and a human approves it before the first run. Same principle as for decisions: the agent proposes,
  the human decides. Status: idea, not built.
