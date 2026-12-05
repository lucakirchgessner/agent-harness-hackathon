# Problem 1: The agent solves a different problem than the one it was asked to solve

**Status:** draft, to be reviewed by the team
**MVP building block:** Mission template
**Depends on:** [Problem 2](problem-2-knowledge.md) (Knowledge: confirmed decisions go into the mission), [Problem 3](harness-checks.md) (Checks: detect ambiguous terms and data conflicts), [Problem 4](harness-risk-guardrails.md) (Guardrails: rule 1 "bind the run to a mission", PII check of the user text)
**Owner:** Oguzhan

---

## 1. What must be solved

The user writes a request in natural language. The agent must solve exactly that request, and a human must be able to check afterwards that it did.

Example from our data (UC1): *"How many vans did Market A sell in Q3 2026?"*

| What "sell" can mean | Source | Result |
|---|---|---|
| invoiced, net of credit notes | glossary K01 | 103 |
| ordered, cancellations removed | glossary K02 | 99 |
| registered to end customers | glossary K03 | 119 |

Without a harness the agent picks one reading silently and answers "103". The number looks right, nobody knows which question it answers, and the next run may pick another reading.

More examples:
- UC1 Q05 *"Compare Market A Q3 actuals with plan"*: Market A is planned on order intake, B and C on invoices. Comparing invoices with an order-intake plan answers a different question.
- UC2 *"Top 5 defects by drivetrain"*: which period, are duplicates counted once, which source decides the drivetrain when the vehicle master contradicts the model name?

## 2. Why the agent runtime alone is not enough

OpenCode and Claude Code take the prompt as it is. Some have a plan mode, but:

| Gap | Consequence |
|---|---|
| The interpretation of the request is free text in the chat | No script can check it; it is lost after the session |
| No acceptance criteria | Nobody can say whether the result is "done" |
| Ambiguous terms are resolved by the model | Silent guessing, different runs give different answers |
| The run is not bound to the request | The agent can drift (extra analyses, other data, other outputs) |
| The handover is not compared with the request | "Looks plausible" replaces "meets the criteria" |

**What we build:** a fixed mission format, a translation step from the user text into that format, a gate that refuses incomplete or ambiguous missions, and a user confirmation before the work starts. The handover is checked against the same mission.

## 3. Flow

```
1. INTAKE       User types a request (UI or OpenCode chat), selects the use case
2. GUARD        Check the user text for personal data before any model call (Problem 4)
3. DRAFT        Model proposes a mission draft: task_id + parameters, chosen ONLY from the
                task catalog in usecase.yaml (no free invention of KPIs, filters or outputs)
4. VALIDATE     Runner checks deterministically: task exists, parameters have valid types and
                allowed values, period parses, required sections filled, no placeholders
5. AMBIGUITY    For every ambiguous term (usecase.yaml: ambiguous_terms -> knowledge_key):
                  - confirmed knowledge entry  -> apply, cite the ID in the mission ("sell per D-001")
                  - none / only proposed       -> clarifying question to the user
                                                  ("What is meant by 'sell'? invoiced / ordered / registered")
                  - user answer                -> stored as confirmed decision (Problem 2)
                  - no answer possible         -> configured assumption, marked "ASSUMPTION" in the mission
6. CONFIRM      User sees "This is how I understood your request" and confirms or corrects
7. FREEZE       Mission is written to the run folder with a hash; the run is bound to it
8. RUN          Agent works only inside the mission (inputs, allowed actions, deliverables)
9. HANDOVER     Every acceptance criterion gets a status; every open question shows its answer
```

Steps 5 and 6 are what actually solve the problem: the agent never starts on a reading the user has not seen.

In the UI pipeline this is the first stage. "Validation needed" = step 5 or 6 waits for the user.

## 4. Rules

These lines go into `AGENTS.md`:

- ALWAYS translate the request into the mission format before doing any work.
- ALWAYS show the user the interpreted mission and wait for confirmation before the run.
- ALWAYS list every ambiguous term with the reading used and its source (knowledge entry ID or `ASSUMPTION`).
- NEVER start work on a mission that fails the gate.
- NEVER add analyses, data sources or outputs that are not in the mission's scope, inputs or deliverables.
- NEVER change the frozen mission during a run. A change of request means a new mission.

## 5. Tools and checks

| What | Code or agent |
|---|---|
| Proposing task and parameters from the user text | **Agent** (constrained to the task catalog, structured output) |
| Task exists, parameter types and allowed values | **Code** |
| Required sections filled, no placeholders like `<short title>` | **Code** |
| Every acceptance criterion has an ID and a deliverable | **Code** |
| Ambiguous terms detected | **Code** (term list in `usecase.yaml`) + Checks findings (Problem 3) + **agent** may raise more |
| Lookup of decisions by `knowledge_key` | **Code** (Problem 2) |
| Criterion status in the handover | **Code** (deliverable produced + linked checks passed); final acceptance stays a human decision |

## 6. Interface to the other modules

### Task catalog in `usecase.yaml`

The model may only choose from this catalog. Example UC1:

```yaml
tasks:
  - id: kpi_question
    description: Answer a sales KPI question
    parameters:
      metric:  {type: enum, values: [invoiced_units, order_intake_net, order_intake_gross, net_revenue_eur, cancellation_rate]}
      market:  {type: enum, values: [A, B, C, all]}
      period:  {type: period}            # e.g. 2026-Q3, 2026-01..2026-10
    deliverable: answers.md
    acceptance:
      - id: T1-1
        text: Every answer states the KPI definition, data source and filters used.
ambiguous_terms:
  sell:         {knowledge_key: uc1.sales_units.definition, options: [invoiced_units, order_intake_net, retail_registrations]}
  ytd:          {knowledge_key: uc1.ytd.cutoff}
  plan:         {knowledge_key: uc1.plan.version, options: [Budget 2026, Forecast 06/2026]}
```

### Mission file (`runs/<run>/mission.md`)

Fixed sections, readable by humans and parsable by scripts. Machine fields in the front matter:

```markdown
---
usecase: uc1
task_id: kpi_question
parameters: {metric: invoiced_units, market: A, period: 2026-Q3}
user_request: "How many vans did Market A sell in Q3 2026?"
status: confirmed            # draft | confirmed
confirmed_by: <name>
hash: <sha256 of this file at freeze>
---
# Mission: Units sold, Market A, Q3 2026
## Goal
## Scope
## Out of scope
## Inputs
## Acceptance criteria         - T1-1: ...   (every criterion has an ID)
## Deliverables                - T1-1 Answer → `answers.md`   (every criterion has a deliverable)
## Open questions              - "sell" = invoiced or ordered? → D-001   (or → open / ASSUMPTION ...)
## Known decisions             filled from knowledge/decisions.yaml (Problem 2)
```

### Findings produced (common finding format)

```json
{
  "id": "F-001", "problem": 1, "type": "ambiguity", "severity": "high",
  "where": "user request: 'sell'",
  "what": "'sell' can mean invoiced (K01), ordered (K02) or registered (K03)",
  "knowledge_key": "uc1.sales_units.definition",
  "evidence": "uc1_kpi_glossary.csv K01, K02, K03",
  "status": "asked_user"
}
```

Further types: `mission_incomplete` (gate failed), `out_of_scope` (agent output not covered by the mission), `criterion_not_met`.

### To the handover

- Section "Mission": user request, interpreted mission, confirmed by whom
- Table: acceptance criterion ID → deliverable → status (`produced, checked` / `not produced` / `failed check`)
- Table: open question → status (`answered by D-xxx` / `proposal, awaiting confirmation` / `open` / `ASSUMPTION`)

### To the UI

- Pipeline stage "Mission" with states `draft`, `validation needed`, `confirmed`
- The clarifying questions are the open `ambiguity` findings; the answer is written via Problem 2 (`knowledge add`)
- Panel "This is how I understood your request" shows the mission draft with a confirm button

## 7. Features

A local prototype of the parts marked ✅ exists (mission gate, criteria and question status in the handover) and can be adapted to the formats above.

### Must have
- [x] **Mission template** with fixed sections (goal, scope, out of scope, inputs, acceptance criteria, deliverables, open questions)
- [x] **Gate:** refuse to run if a section is empty, a placeholder is left, a criterion has no ID or no deliverable
- [x] **Handover:** status per acceptance criterion and per open question
- [ ] **Draft from user text:** model proposes task + parameters from the task catalog only
- [ ] **Validation** of task and parameters by code
- [ ] **Ambiguity:** detect terms, look up knowledge, ask the user if not confirmed
- [ ] **Confirmation** by the user before the run; mission frozen with hash

### Should have
- [ ] **Known decisions and learnings** loaded into the mission at start (Problem 2)
- [ ] **Out-of-scope check:** outputs not listed in the deliverables are reported as findings
- [ ] **UI panel** "This is how I understood your request"

### Could have
- [ ] Several questions in one request become several missions
- [ ] Mission history per use case (what was asked how often, which terms were ambiguous) as learnings

## 8. Suggested commands

```
python harness.py mission draft  --usecase uc1 --prompt "How many vans did Market A sell in Q3?"   # writes a draft
python harness.py mission check  runs/<run>/mission.md        # gate: prints problems or "ok"
python harness.py mission confirm runs/<run>/mission.md --by <name>   # freezes with hash
python harness.py run runs/<run>/mission.md                   # refuses unconfirmed or changed missions
```

## 9. Acceptance tests

| # | Test | Expected |
|---|---|---|
| 1 | UC1: "How many vans did Market A sell in Q3?" with no confirmed decision for `uc1.sales_units.definition` | Mission draft lists "sell" as open question; UI asks; no number before the answer |
| 2 | Same request after the user answered "invoiced" | No question; mission cites D-xxx; answer 103 with definition K01 |
| 3 | Delete the goal of a mission, or leave `<short title>` | Gate fails with the concrete problems; nothing runs |
| 4 | Request mentions a KPI that is not in the task catalog ("profit margin") | Draft rejected; user told which tasks are available |
| 5 | Mission confirmed, then edited by hand before the run | Run refuses (hash mismatch) |
| 6 | UC2: "Top defects for electric vans last year" | Same code; period and drivetrain parameters validated; duplicates rule shown in the mission |
| 7 | Handover of any run | Every criterion ID has a status; every open question shows its answer or "open" |

Must work for UC1 **and** UC2 without code changes.

**Demo for the pitch:** test 1 followed by test 2, live: the harness asks "What is meant by 'sell'?" instead of guessing.

## 10. Open questions

- Does the user always pick the use case in the UI, or should the harness detect it from the text?
- One question per mission, or a whole list (like the 10 UC1 questions) as one mission?
- Who may confirm a mission in the demo: any team member?
- Mission format: Markdown with front matter (proposed, readable) or pure YAML (like `decisions.yaml`)?
- Office hours: is "sell" defined by the business, or is the ambiguity itself the point of the exercise?
