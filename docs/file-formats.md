# File formats for the UI

The UI reads and writes the same files as `harness.py`. It needs no logic of its own.
All paths are relative to the repository root. Example runs are in `runs/`.

## What the UI reads

| Path | Written by | Use in the UI |
|---|---|---|
| `runs/.current` | `mission draft` | name of the newest run folder (one line, not committed) |
| `runs/<run>/mission.json` | `mission draft`, `mission confirm` | mission stage: status, tasks, open questions |
| `runs/<run>/mission.md` | same | the mission as text ("this is how I understood the request") |
| `runs/<run>/usecase.yaml` | `mission draft --data / --prompt` | the effective configuration of that run (only for such runs) |
| `runs/<run>/findings.json` | `mission draft`, `profile`, `handover` | traps and check findings |
| `runs/<run>/handover.json` | `handover` | results, evidence, assumptions, open points, cost |
| `runs/<run>/handover.md` | `handover` | the same content as a readable page |
| `runs/<run>/trace.jsonl` | every command | log: what happened when, what was refused |
| `runs/<run>/evidence.jsonl` | `sql` | every query with its evidence ID |
| `runs/<run>/questions.jsonl` | `ask` | questions the agent asked the human during the run, pending or answered |
| `knowledge/decisions.md`, `knowledge/learnings.md` | `knowledge add/propose/confirm` | decisions and learnings |

`runs/<run>/result*.json` is the agent's raw output. Show `handover.json` instead: it is checked and masked.

## What the UI writes

Only decisions and the confirmation, and only through the CLI, so that format and IDs stay consistent:

```bash
python3 harness.py knowledge add --key <key> --answer "<answer>" --reason "<reason>" --source "<source>" --decided-by <name>
python3 harness.py knowledge confirm <D-id> --decided-by <name>      # accept a proposal of the agent
python3 harness.py mission set --section "<Goal|Scope|Out of scope|Rules>" --text "<new body>" [--by <name>]
python3 harness.py mission confirm --by <name>
python3 harness.py handover                                          # re-run the checks and rewrite the handover
```

`mission set` works only while the mission is a draft. `--text` may contain line breaks (or `\n`); Scope and
Out of scope become one bullet per line, Rules one line per rule as `- ALWAYS: <text>` or `- NEVER: <text>`.
Acceptance criteria, Deliverables, Inputs, Open questions and Known decisions can not be changed. The command
prints the result of the gate; a confirmed mission refuses the change.

A question the agent asks during the run (see `questions.jsonl` below) is answered like every other one:
`knowledge add --key <its key> ...`. The waiting `ask` command picks the answer up within two seconds.

`--run <run>` in front of the command addresses a run other than the current one.

The UI in `frontend/app.py` does exactly this. To run the agent for a confirmed mission it starts
`opencode run --standalone --agent harness "<message>"` with `HARNESS_RUN=<run>` in the environment, writes the
agent's transcript to `runs/<run>/agent.log` and its process ID to `runs/<run>/agent.pid` (both not committed),
and follows `trace.jsonl` for the live progress.

## Starting a run: use case, data folder, request

```bash
python3 harness.py mission draft uc1                                    # a configured use case with its task list
python3 harness.py mission draft --data <folder> --prompt "<request>"   # a request in your own words on any CSV folder
python3 harness.py mission draft uc1 --prompt "<request>"               # a request on the data of a configured use case
```

- `--data <folder>`: absolute or relative to the repository. If a file in `usecases/` is configured for that folder,
  its decision points, trap checks and limits apply. Otherwise the run uses a generic configuration: the automatic
  profiling (duplicates, missing values, date formats, spelling variants, personal data, injections) needs none.
  The use case ID of a generic run is the folder name in lower case with `_` (e.g. `shop_data`).
- `--prompt "<request>"`: the mission has one task, `REQ-1`. The agent writes one result item per question in the
  request (`A1`, `A2`, ...) with the question text in the field `question`. Only decision points that the request
  touches are asked; the others are listed in `irrelevant_keys` of the run's configuration.
- A run started with `--data` or `--prompt` stores its effective configuration in `runs/<run>/usecase.yaml` and is
  bound to it. Runs without that file use `usecases/<usecase>.yaml`.
- A refused draft (folder missing, no CSV, request without data, generic folder without a request) leaves no run folder.

## `runs/<run>/mission.json`

```json
{
  "usecase": "uc1", "run": "uc1-20261205-164434", "title": "Sales KPIs", "goal": "...",
  "request": "How many vans did Market A sell in Q3 2026?", "data_dir": "data/UC1_sales_kpis",
  "rules": {"always": ["state the glossary ID"], "never": ["name a dealer employee"]},
  "edits": [{"ts": "2026-12-05T18:46:49+01:00", "section": "Goal", "by": "Luca"}],
  "status": "draft | confirmed", "confirmed_by": "Luca", "confirmed_at": "2026-12-05T16:51:29+01:00", "hash": "sha256...",
  "tasks": [{"id": "T1-1", "task": "...", "acceptance": "...", "deliverable": "...", "items": 10}],
  "questions": [{
    "key": "uc1.market.definition",
    "question": "Which market does a transaction belong to when a dealer changed market?",
    "options": ["K07: ...", "K08: ..."],
    "affects": ["Q01", "Q02"],
    "blocking": true,
    "status": "open | decided | assumption",
    "decision": "D-002", "assumption_id": "A-01", "answer": "...", "proposal": "D-007: ...",
    "findings": ["F-021"]
  }]
}
```

`request` is the user's text when the run was started with `--prompt`, otherwise `null`. `data_dir` is the data
folder, relative to the repository or absolute. A request task has `"free_items": true` and `"items": 1`.

`rules` are the project's own rules (block `rules` in the project file, or set with `mission set --section Rules`).
They are printed in `mission.md` under "Rules" and are binding for the agent in addition to `AGENTS.md`.
`edits` lists what a human changed in the draft with `mission set` (absent if nothing was changed).

UI states of the mission stage: `draft` with at least one question `open` means "validation needed",
`draft` without open questions means "ready to confirm", `confirmed` means running or done.
The clarifying questions for the user are the entries with `status: open`.

## `runs/<run>/findings.json`

`{"findings": [ ... ]}`, each entry in the common finding format:

```json
{
  "id": "F-013", "problem": 3, "type": "duplicate", "severity": "high",
  "where": "uc1_orders", "what": "6 exact duplicate row(s) (of 806). ...",
  "knowledge_key": null, "evidence": "SELECT ...", "status": "open",
  "phase": "profile | scan | check",
  "records": ["O000060", "O000123"], "count": 6, "options": [], "item": "Q03", "task": "T1-1", "decision": "D-002"
}
```

| Field | Values |
|---|---|
| `problem` | 1 to 5, the problem on the case slide |
| `type` (profile) | `ambiguity`, `conflict`, `duplicate`, `duplicate_key`, `missing_value`, `date_format`, `spelling_variant`, `orphan`, `master_data_conflict`, `invalid_reference`, `pii`, `injection`, `known_decision`, `proposal_unconfirmed`, `footprint` |
| `type` (check) | `missing_item`, `unknown_item`, `missing_field`, `missing_evidence`, `evidence_mismatch`, `value_not_in_evidence`, `invalid_label`, `quote_not_found`, `finding_not_covered`, `undecided`, `decision_not_cited`, `unknown_decision`, `mission_invalid`, `out_of_scope`, `pii`, `injection`, `commitment`, `check_error`, `cost_unknown`, `budget_exceeded` |
| `severity` | `low`, `medium`, `high` |
| `status` | `open`, `asked_user`, `resolved_by_knowledge`, `assumption`, `resolved` |
| `phase` | `profile` (before the agent works), `scan` (output scan), `check` (after the agent worked) |

Optional fields are only present when they apply.

## `runs/<run>/handover.json`

```json
{
  "run": "...", "usecase": "uc1", "title": "Sales KPIs", "generated_at": "...",
  "request": null, "data_dir": "data/UC1_sales_kpis",
  "status": "PASSED | REVIEW | FAILED",
  "summary": {"verified": 1, "assumption": 11, "problem": 0, "items": 12},
  "mission": {"goal": "...", "status": "confirmed", "confirmed_by": "...", "confirmed_at": "...", "hash": "...", "hash_valid": true,
              "rules": {"always": [], "never": []}, "edits": []},
  "criteria": [{"id": "T1-1", "task": "...", "acceptance": "...", "deliverable": "...", "items": 10,
                "status": "produced, checked | failed check | not produced", "produced": 10, "problems": 0}],
  "blocking_questions": [],
  "questions": [],
  "run_questions": [{"id": "RQ-01", "ts": "...", "key": "uc1.a11.closed_dealer", "question": "...", "options": ["yes", "no"],
                     "affects": ["Q01"], "status": "pending | answered", "decision": "D-006"}],
  "results": [{
    "id": "Q01", "task": "T1-1", "question": "How many vans did Market A sell in Q3 2026?",
    "answer": "...", "value": 103, "labels": [], "flags": [],
    "status": "verified | assumption | problem",
    "source": {"definition": "...", "data": "...", "filters": "...", "quote": ""},
    "how": ["step", "step"], "evidence": ["E-060"], "knowledge_refs": ["D-001"], "assumptions": ["A-03"],
    "open_points": [], "problems": [],
    "checks": [{"check": "evidence_reproduced", "ok": true, "detail": "E-060 re-run with an identical result."}]
  }],
  "assumptions": [{"id": "A-01", "key": "uc1.ytd.cutoff", "text": "...", "affects": ["Q07"], "changeable": true}],
  "decisions_applied": [{"id": "D-001", "key": "...", "answer": "...", "decided_by": "...", "date": "...", "used_by": ["Q01"]}],
  "new_decisions": [],
  "traps": [],
  "check_findings": [],
  "open_points": [{"kind": "question | question asked during the run | run | item needs review | open point | proposal awaiting confirmation | check note", "ref": "Q05", "text": "..."}],
  "verified": [{"check": "Stated values are cells of the cited evidence", "ok": true, "detail": "10 of 10 value(s) confirmed"}],
  "not_verified": ["..."],
  "details": {
    "evidence": [{"id": "E-060", "sql": "SELECT ...", "rows": 1, "columns": ["units"], "result_hash": "...", "reproduced": true}],
    "log": "runs/<run>/trace.jsonl",
    "cost": {"model": "...", "cost_usd": 0.0442, "tokens": {"input": 0, "output": 0, "reasoning": 0, "cache_read": 0, "cache_write": 0},
             "sql_calls": 89, "rows_returned": 559, "commands": 133, "duration_s": 928},
    "model": "...", "duration_s": 928, "config": "usecases/uc1.yaml", "config_version": "..."
  }
}
```

- `request`, `data_dir`: as in `mission.json`. In a result, `question` is the text from the task's item list, or the
  item's own `question` field for a request task. For a request task the criterion's `items` equals `produced`.
- `questions`, `blocking_questions`: same shape as in `mission.json`. `traps`, `check_findings`: finding format.
- `results[].checks`: the checks that applied to this result and whether it passed them, decided by code only.
  IDs: `required_fields`, `evidence_reproduced` (the cited queries were re-run with an identical result),
  `value_in_evidence` (the value is a cell of the cited evidence), `labels_allowed`, `quote_found`,
  `decisions_cited` (every cited D-ID and A-ID is valid, none required by the mission is missing), `output_scan`
  (no personal data, injected instructions or forbidden commitments). A check that did not apply is not listed.
- `run_questions`: the entries of `questions.jsonl`. A pending one is also an open point of kind
  `question asked during the run`. It turns to `answered` as soon as its key has a confirmed decision.
- Result status: `verified` = all checks passed. `assumption` = all checks passed, depends on a declared assumption.
  `problem` = at least one check failed; the reasons are in `problems`.
- Run status: `PASSED` = no high check finding. `REVIEW` = some items need a human. `FAILED` = mission not
  confirmed or changed, a deliverable missing, or a check crashed.

## `knowledge/decisions.md` and `knowledge/learnings.md`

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
- run: uc1-20261205-164434
```

One `## <id> <key>` heading per entry, then `- field: value` lines. `status`: `proposed` (agent, not applied),
`confirmed` (human), `superseded` (replaced, with `superseded_by`). `scope`: the use case or `shared`.
Learnings use `L-` IDs and the same fields.

## `runs/<run>/questions.jsonl`

Written by `python3 harness.py ask --key <key> --question "<text>" [--options "a|b"] [--affects "A1,A2"] [--wait <s>]`,
which the agent calls when something unclear comes up during the work. One line per question:

```json
{"id": "RQ-01", "ts": "2026-12-05T18:47:03+01:00", "key": "uc1.a11.closed_dealer", "question": "Do A11 invoices after closing count for Market A?", "options": ["yes", "no"], "affects": ["Q01", "Q07"], "status": "pending", "decision": null}
```

The line is written before the command starts waiting (default 90 seconds, at most 110), so the UI can show the
question at once. An answer stored with `knowledge add --key <key> ...` ends the wait: the command prints
`ANSWER D-xxx: ...` and the entry becomes `"status": "answered", "decision": "D-xxx"`. Without an answer the command
prints `NO ANSWER YET`, the entry stays `pending`, and the agent has to go on with a declared assumption.
`ask` is refused before the mission is confirmed. The same key asked again reuses its entry.

## `runs/<run>/trace.jsonl` and `evidence.jsonl`

```json
{"ts": "2026-12-05T16:52:21+01:00", "command": "sql SELECT ...", "outcome": "ok", "ms": 124, "evidence": "E-020", "rows": 3}
{"ts": "...", "command": "sql SELECT 1", "outcome": "refused: The mission is not confirmed. ...", "ms": 90}
{"id": "E-020", "ts": "...", "sql": "SELECT ...", "rows": 3, "columns": ["market", "n"], "result_hash": "...", "masked": 0, "injection_flags": 0}
```

Evidence stores the query and a hash of its result, never the rows.
