# The project file

A project file is everything the harness knows about one use case. It is the only thing that
changes between use cases; the core in `harness/` stays the same. One file per project:
`usecases/<id>.yaml`.

## Starting fresh: create one from a data folder

```bash
python3 harness.py project init --data <folder with CSV files> [--name <id>] [--title "<title>"]
```

No model is involved. The harness reads the CSV headers and writes what can be derived from them:

| Detected | How |
|---|---|
| tables | one per CSV file |
| tasks | a table with the columns `task_id`, `task`, `acceptance_criteria` |
| keys | the first column of a table when its name ends in `_id` or `_ref` |
| relations | a column whose name is the key column of another table (checked for orphans) |
| conflicts | a table with the columns `term` and `definition` (the same term defined twice) |

What a human still adds: the goal, the rules, and the unclear points. The command prints the
three `project set` calls for that. `--force` overwrites an existing file. A folder that already
belongs to another project is refused.

## Look at it

```bash
python3 harness.py project list [--json]
python3 harness.py project show <id> [--json]
```

## Edit it

One change per call. The rest of the file is kept; comments written by hand inside the file are
replaced by the standard one-line comment per block.

```bash
python3 harness.py project set <id> --field goal --text "Answer questions about shop orders."
python3 harness.py project set <id> --field rules.never --text "Name a customer in an answer.
Promise a delivery date."
python3 harness.py project set <id> --decision-point '{"key": "<id>.amount.currency", "question": "Which currency are the amounts in?", "options": ["EUR", "USD"]}'
python3 harness.py project set <id> --remove-decision-point <id>.amount.currency
```

| `--field` | Value |
|---|---|
| `title`, `goal` | one text |
| `scope`, `out_of_scope`, `rules.always`, `rules.never`, `risk.forbidden_phrases` | a list, one entry per line; empty text empties the list |

The file can also be edited by hand. It must stay valid YAML; `project show <id>` tells you if it is not.

## The blocks

```yaml
title: Shop orders                      # name in the mission and the handover
data_dir: data/shop                     # folder with the CSV files, read only

goal: Answer questions about shop orders.
scope:
- The request, answered from the tables in the data folder
out_of_scope:
- Changing the input data

rules:                                  # rules for the agent in this project, shown in every mission
  always:
  - State the currency of every amount.
  never:
  - Name a customer in an answer.

tasks_table: shop_tasks                 # only if the data brings a task table
tasks:                                  # what must be delivered and how it is verified
  T-1:
    deliverable: One result item (id T-1)
    required_fields: [answer, evidence]
    verify_value: true                  # the stated value must be a cell of the cited query

decision_points:                        # unclear points
- key: shop.amount.currency             # <project>.<topic>.<detail>, the lookup key in knowledge/
  question: Which currency are the amounts in?
  options: [EUR, USD]
  blocking: true                        # ask the human once, the answer is stored as a decision
- key: shop.duplicates.handling
  question: How are exact duplicate rows treated?
  blocking: false                       # do not ask: use the default as a declared assumption
  default: Exact duplicate rows are counted once.

profile:                                # trap checks the generic profiler can not guess
  keys: {orders: order_id}
  relations:
  - {from: orders.customer_id, to: customers.customer_id}
  conflicts:
  - {table: glossary, group_by: term, id: term_id, value: definition}

risk:
  forbidden_phrases: ['\bwe guarantee\b']   # regular expressions that must not appear in an output

limits: {max_sql_calls: 200, max_rows: 200, budget_usd: 5.0}
```

Further options of a task (`items_sql`, `allowed_labels_sql`, `quote_source_sql`,
`cover_finding_types`) and custom SQL checks under `profile.checks` are shown in
`usecases/uc1.yaml` and `usecases/uc2.yaml`.

## Which project a data folder gets

`mission draft --data <folder>` looks for the project in this order:

1. a project whose `data_dir` is this folder (`matched_by: path`)
2. exactly one project whose data folder has the same CSV file names, for a copy of the data in
   another place (`matched_by: file names`)
3. no project: generic mode

The choice is stored in `runs/<run>/usecase.yaml`.

## Without a project file

The harness still works on any folder with CSV files:

- generic profiling: exact duplicates, missing values, mixed date formats, spelling variants,
  personal data, injected instructions
- free requests only (`--prompt`), because no tasks are known
- no questions before the run, because no unclear points are defined
- all generic checks: every number is a cell of a logged query, queries are re-run, outputs are scanned

Not available without a project file: orphan and conflict checks, project rules, questions and
declared assumptions, and task-specific verification such as allowed labels or quotes.
