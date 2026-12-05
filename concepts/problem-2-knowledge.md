# Problem 2: Knowledge gets lost between sessions, people and tasks

**Status:** concept, ready for the prototype
**MVP building block:** Knowledge
**Depends on:** Problem 3 (Checks: detects unclear points), Problem 1 (Mission: loads knowledge at start)
**Original notes:** [img/problem-2-knowledge-notes.webp](img/problem-2-knowledge-notes.webp)

---

## 1. What must be solved

No decision, piece of knowledge, or already known and solved problem may be lost or forgotten. That holds:

- **between sessions:** the next run must not ask the same question again
- **between people:** a teammate's agent knows what was decided in my session
- **between tasks and use cases:** a general decision (e.g. "a draft never overrides an approved source") applies to UC1, UC2 and UC3

## 2. Why Claude Code and OpenCode alone are not enough

Both tools already persist files (`AGENTS.md`, `CLAUDE.md`, Claude Code auto-memory, session history). That is the mechanism, but it does not solve the problem:

| Gap | Example |
|---|---|
| Memory is per user and machine | Claude Code auto-memory lives in `~/.claude/projects/...` on one laptop. A teammate's agent never sees it. |
| The model decides what to remember | It may remember nothing, or store a guess as a fact. Nobody confirms it. |
| Free text without fixed fields | Whether "market definition" is already decided can only be found by the model interpreting prose. No script can check it. |
| Looking things up is optional | The agent decides itself whether to check memory before asking. |
| Tied to one tool | OpenCode cannot read Claude Code memory, and the Streamlit UI cannot read either. |

**What we build is therefore not the storage, but the rules around it:** what is stored, where, in which form, when it is read and written, and who confirms it.

## 3. Flow

```
1. Agent works through the mission (OpenCode)
2. Unclear point detected
     - automatically by the Checks module (Problem 3), e.g. glossary K07 contradicts K08
     - or raised by the agent itself during the work
3. Look up in the knowledge base by key
     - found and status = confirmed  -> apply, cite the entry ID in the result
     - found but status = proposed   -> treat as not decided, go to 4
     - not found                     -> go to 4
4. Ask the user (OpenCode chat or the Escalations tab in the UI)
5. Store the answer as a new entry (status = confirmed, because a human gave it)
6. Report: every decision based on an existing entry is reported
     - in the run (message to the user)
     - in the handover with the entry ID ("market per D-004")
```

Step 5 is what actually solves the problem. Without it, the next run asks the same question again.

## 4. Where is the knowledge stored?

**In the repository, in `knowledge/`, versioned with Git.**

- Everyone on the team has the same knowledge after `git pull`.
- OpenCode, Claude Code, the harness script and the Streamlit UI all read the same files.
- Every change is traceable (who, when, what) through Git history.

```
knowledge/
  decisions.yaml    decisions made by a human, one entry per unclear point
  learnings.yaml    observations that should guide the next run
```

`knowledge/` contains only confirmed or proposed knowledge. It does not contain raw data, run results, personal data or secrets. Those belong in `data/` or the run folder.

## 5. In which form? How is it found next time?

Every entry has fixed fields. Lookup goes through the **`key`**, not through free text. That way a script can check deterministically whether something is already decided.

### Decision entry (`knowledge/decisions.yaml`)

```yaml
- id: D-004                         # unique, sequential
  type: decision                    # decision | principle
  key: uc1.market.definition        # stable lookup key, see section 6
  question: Which market counts when a dealer changes market?
  answer: Market according to the dealer master at invoice date (glossary K07)
  reason: K07 is time-based and covers dealer B07 moving from B to C on 2026-07-01
  source: uc1_kpi_glossary.csv K07/K08; office hours 2026-12-05 13:00
  decided_by: Luca                  # always a human
  date: 2026-12-05
  status: confirmed                 # proposed | confirmed | superseded
  scope: uc1                        # uc1 | uc2 | uc3 | shared
  superseded_by: null               # ID of the newer entry, if status = superseded
```

A **principle** is a decision that applies across use cases (`scope: shared`). Example (to be confirmed by the team, not decided yet):

```yaml
- id: D-001
  type: principle
  key: shared.source_precedence.draft_vs_approved
  question: Which source wins when an approved document and a draft contradict each other?
  answer: The approved source wins. The draft is reported but not applied.
  reason: Applies to KPI glossary vs. slide deck (UC1), catalog v1/v2 (UC2), guidelines v1 vs. v2 draft (UC3)
  source: team decision
  decided_by: team
  date: 2026-12-05
  status: proposed
  scope: shared
```

### Learning entry (`knowledge/learnings.yaml`)

Learnings are not applied as answers. They are added as hints to the mission of the next run.

```yaml
- id: L-001
  key: uc2.workshop_codes.reliability
  text: Workshop-entered defect codes are often wrong. Always check them against the report text.
  source: run uc2-2026-12-05T15-10
  proposed_by: agent
  date: 2026-12-05
  status: confirmed
  scope: uc2
```

### Field rules

| Field | Rule |
|---|---|
| `key` | Required. Lowercase, dot-separated: `<scope>.<topic>.<detail>`. The same unclear point always produces the same key. |
| `status` | The agent may only write `proposed`. Only a human sets `confirmed`. Only `confirmed` entries are applied. |
| `source`, `reason` | Required. Without them the "decided based on existing entry" report cannot say why. |
| `scope` | Required. `shared` entries apply to every use case. |
| `superseded` | Entries are never deleted. A newer decision sets the old one to `superseded` and links it via `superseded_by`. |

## 6. Interface to the other modules

### From Checks (Problem 3): every unclear point carries a key

The module that detects an unclear point must deliver the lookup key with it. This must be agreed with the person building Problem 3. Example finding (common finding format of the harness):

```json
{
  "id": "F-012",
  "problem": 3,
  "type": "conflict",
  "severity": "high",
  "where": "uc1_kpi_glossary.csv: K07, K08",
  "what": "Two definitions of 'Market' (at transaction time vs. current master data)",
  "knowledge_key": "uc1.market.definition",
  "evidence": "SELECT * FROM uc1_kpi_glossary WHERE term = 'Market'",
  "status": "open"
}
```

Key convention for generated conflicts: `<usecase>.<normalized term>.<aspect>`, for example `uc1.revenue.fx_rate`, `uc2.severity.D-ENG-02`, `uc2.warranty.market_c`, `uc3.guidelines.max_words`.

### To Mission (Problem 1)

At `init`, all `confirmed` entries with `scope` = current use case or `shared` are written into the mission under "Known decisions" and "Hints from previous runs".

### To Handover

The handover contains a section "Decisions applied" listing every entry ID used, and a section "New decisions in this run" listing entries created from user answers.

### To the UI (Streamlit)

- The Escalations tab lists open findings that have a `knowledge_key` without a confirmed entry.
- The user enters the answer there; the UI writes a new `confirmed` entry to `decisions.yaml`.
- The UI only reads and writes the YAML files. It contains no logic of its own.

## 7. Features

### Must have

- [ ] **Read:** look up an entry by `key`; only `confirmed` entries count
- [ ] **Write:** store a user answer as a new `confirmed` entry; the agent can only add `proposed` entries
- [ ] **Ask the user:** if no confirmed entry exists, ask instead of deciding silently
- [ ] **Report:** when a decision is based on an existing entry, say so with the entry ID, in the run and in the handover
- [ ] **Load at start:** confirmed decisions and learnings for the use case and `shared` go into the mission
- [ ] **Check:** a run fails the check if an unclear point in the handover has neither a knowledge entry ID nor "asked user, stored as D-xxx"

### Should have

- [ ] **Scope:** `shared` principles apply to every use case
- [ ] **Learnings:** separate from decisions, used as hints in the mission
- [ ] **Escalations tab in the UI** to answer open points and write entries

### Could have

- [ ] **Superseding:** a new decision replaces an old one; the old one stays with status `superseded`
- [ ] **Search without key:** for questions the agent raises itself, keyword search over `question` and `answer`; the agent must cite an entry or write "not found, asked user"
- [ ] **Propose learnings:** at handover the agent proposes learnings (`proposed`), a human confirms them

## 8. Suggested commands

These are called by the harness, by OpenCode (via a custom command or skill), and by the UI:

```
python harness.py knowledge lookup <key>                    # prints the entry or "not found"
python harness.py knowledge add --key ... --answer ... --reason ... --source ... --decided-by ...   # confirmed, human only
python harness.py knowledge propose --key ... --answer ... --reason ... --source ...               # proposed, agent
python harness.py knowledge confirm <id> --decided-by <name>
python harness.py knowledge list [--scope uc1] [--status confirmed]
```

## 9. Acceptance tests

| # | Test | Expected |
|---|---|---|
| 1 | Run UC1 twice. Between the runs, answer the open "market definition" question. | Run 1 asks. Run 2 does not ask and cites the entry ("market per D-004"). |
| 2 | The agent tries to store an answer itself. | The entry has `status: proposed` and is not applied in the next run. |
| 3 | Look at the handover of any run. | Every unclear point has a knowledge entry ID or "asked user, stored as D-xxx". |
| 4 | Run UC2 with the same code. | Knowledge works without code changes; keys like `uc2.severity.D-ENG-02` are stored and found. |
| 5 | A `shared` principle is confirmed, then UC3 runs. | The principle is applied in UC3 and reported with its ID. |
| 6 | A teammate pulls the repo and runs UC1. | Their run uses the same decisions without asking again. |

**Demo for the pitch:** test 1, live, in under a minute.

## 10. Open questions

- **"Synchronisation" in the notes:** does it mean sync between team members and tools (solved by Git), or between runs (solved by the read and write flow)? To be clarified.
- Who may confirm decisions in the demo: any team member, or one named "business owner"?
- Should office hours answers (13:00) be entered as decisions with `source: office hours`? Proposed: yes.
