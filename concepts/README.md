# Concepts: how the harness solves the five problems

One file per problem from the case slide. Each file is written so that an AI agent can build the first prototype from it: flow, data formats, interfaces, features and acceptance tests.

| # | Problem | MVP building block | Concept | Status |
|---|---|---|---|---|
| 1 | The agent solves a different problem than the one it was asked to solve | Mission template | [problem-1-mission.md](problem-1-mission.md) | draft |
| 2 | Knowledge gets lost between sessions, people and tasks | Knowledge | [problem-2-knowledge.md](problem-2-knowledge.md) | ready for the prototype |
| 3 | Results look plausible but are wrong (conflicting definitions, bad data) | Checks | [harness-checks.md](harness-checks.md) | |
| 4 | Risks go unnoticed (personal data, prompt injections, forbidden commitments) | Rules, Checks | [harness-risk-guardrails.md](harness-risk-guardrails.md) | |
| 5 | Costs, tools and prompts grow with every new use case | Shared core + use-case config | open | |
| - | Handover (result, evidence, open points, verified vs. unverified) | Handover | open | |

New concepts start from [_template.md](_template.md).

The overall architecture, file layout, module contract and implementation order are in [architecture.md](architecture.md).

## Principles that apply to every concept

- **Use-case-agnostic:** no `if usecase == ...` in the code. Everything use-case-specific lives in `usecases/<id>/usecase.yaml`. Every module must work for UC1 and UC2.
- **Code for guarantees, agent for judgement:** checks that must always hold are deterministic code; classifying, choosing and wording is the agent's job.
- **Report, never silently resolve:** contradictions, traps and unclear points become findings in the common finding format and appear in the handover.
- **Self-report is not evidence:** only what a check has confirmed counts as verified.
- **The harness runs without the UI:** the Streamlit UI only reads and writes files in the run folder and `knowledge/`.
- **Agent runtime:** OpenCode (with the OpenRouter key). Nothing may depend on features only one runtime has.

## Common finding format

Every module reports its results in this format. The handover and the UI just collect all findings.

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

| Field | Values |
|---|---|
| `problem` | 1 to 5 (which slide problem the finding belongs to) |
| `type` | e.g. `conflict`, `duplicate`, `missing_value`, `orphan`, `injection`, `pii`, `commitment`, `ambiguity` |
| `severity` | `low`, `medium`, `high` |
| `knowledge_key` | optional; set when the finding needs a decision (see Problem 2) |
| `status` | `open`, `resolved_by_knowledge`, `asked_user`, `resolved`, `ignored_with_reason` |
