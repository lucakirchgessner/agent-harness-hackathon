# Agents Need a Harness: Case 2

START Stuttgart x Capgemini AI Hackathon, Saturday, December 5, 2026

We are working on **Case 2: Agents Need a Harness**. The case partner is Mercedes-Benz Vans (Jörg Kramarczyk).

## The prototype

A thin, use-case-agnostic harness: OpenCode is the agent, `harness.py` is the deterministic layer,
OpenCode permissions and a small plugin enforce the guardrails. Start with
[docs/overview.md](docs/overview.md) (five minutes), details in [concepts/architecture.md](concepts/architecture.md).

**Let an agent install it:** give your coding agent (Claude Code, Codex, Cursor ...) this prompt. The steps,
checks and troubleshooting are in [INSTALL.md](INSTALL.md).

```text
Clone https://github.com/lucakirchgessner/agent-harness-hackathon, read INSTALL.md in the repository root
and follow it step by step. Stop and ask me where the guide says to ask the human.
```

**Or start it yourself in one step** (after "Download ZIP" or `git clone`). For the pitch, `./demo.sh` starts the
same UI with an empty knowledge base, see [docs/pitch-demo.md](docs/pitch-demo.md):

| System | How |
|---|---|
| macOS | double-click `Start Harness.command` (first time: right-click, Open) |
| macOS, Linux | `./start-ui.sh` |
| Windows | double-click `start-ui.bat` (viewing runs; starting new runs is tested on macOS only) |

The script creates `.venv`, installs `duckdb`, `pyyaml` and `streamlit`, and opens the UI at http://localhost:8501.
The three example runs in `runs/` can be viewed right away. To start new runs you also need:

```bash
npm install -g @opencode/cli        # OpenCode V2, the agent runtime
```

and an OpenRouter key, entered once in the UI under "Einstellungen" (stored in `.env`, never committed).

The UI works like a coding-agent chat and is built for one thing: you can follow what the tool does, did and is doing.

- **Prompt and data folder:** choose the folder with the CSV files and type the request, or run all tasks of a project.
  A copied folder is recognised by its file names. For a new folder the UI creates the project file.
- **Projects:** goal, rules (always / never), unclear points (ask or assume) and trap checks of a project are
  shown on one page and can be edited there. This file is the only thing that changes per use case.
- **Mission in the chat:** the harness shows how it understood the request. You can change goal, scope and rules
  before you confirm. Nothing runs before the confirmation.
- **Questions:** before the run for every point marked "ask", and during the run when the agent hits something
  unclear (`harness.py ask`). Every answer is stored as knowledge and not asked again.
- **Answers with checks and sources:** each answer shows the number, the checks it passed, and an icon that opens
  definition, data source, filters, the evidence query and the decision it rests on, with a link to that entry.
- **Trajectory:** every step of the run in plain language (who did what, when, what was refused), live next to
  the chat and kept afterwards. A small architecture view highlights where the harness is right now.
- **Usage:** tokens, cost, queries and duration per run, and the total over all runs.
- **Export:** the handover as Markdown, JSON, or a zip with every file of the run.

Without the UI the same run works in the OpenCode chat: `./start.sh`, then `/mission uc1`.

| Path | What |
|---|---|
| `harness.py`, `harness/` | the shared core: mission, knowledge, trap detection, masked data access, checks, handover |
| `usecases/uc1.yaml`, `usecases/uc2.yaml` | everything that differs between use cases |
| `AGENTS.md`, `opencode.jsonc`, `.opencode/` | rules for the agent and the permissions and plugin that enforce them |
| `frontend/app.py` | the Streamlit UI: reads the run files, writes only through `harness.py` |
| `knowledge/` | decisions and learnings, versioned with Git |
| `runs/<run>/` | one folder per run: mission, findings, evidence, results, handover |

### External sources, models, data and assets

| What | Name | Used for |
|---|---|---|
| Data | Synthetic data sets of Case 2 ("Agents need a harness"), provided by the organisers and the case partner Mercedes-Benz Vans. Fully fictional. In `data/`, unchanged. | the two use cases |
| Case material | Guidebook text and case slides of the START Stuttgart x Capgemini AI Hackathon, in this README and `docs/slides/` | task description |
| Model | `deepseek/deepseek-v4.1-flash-1017` via OpenRouter (key provided by the organisers) | the agent in all runs in `runs/`; set in `opencode.jsonc`, any other model works |
| Agent runtime | OpenCode 2.4.5 (`@opencode/cli`, open source) | agent loop, tools, permissions, plugin API |
| Libraries | DuckDB (MIT), PyYAML (MIT), Streamlit (Apache 2.0) | queries over the CSV files, configuration, UI |
| AI coding tools | Claude Code (Anthropic) | most of the code, tests and documentation were written with it, directed and reviewed by the team |
| Own work | concepts in `concepts/`, defaults in `defaults/`, cross-check in `reference/`, architecture graphic in `docs/` | made by the team during the event |

No other external assets are used: no images, fonts, icon sets or code from other projects. The harness itself calls no model.

> Source: [Notion Guidebook](https://start-stuttgart.notion.site/AI-Hackathon-Capgemini-START-Stuttgart-Guidebook-429c59784739816fab51ea2029a29100) plus the case slides in [docs/slides/](docs/slides/). Everything below was copied from the guidebook on the morning of the event. Check Discord for last-minute changes.

---

## Key facts

| | |
|---|---|
| **Submission deadline** | **8:00 PM**. After that, nothing can be changed |
| **What to submit** | Prototype or presentation, plus a link to the code (the jury must be able to open it) |
| **Submission form** | [Project Submission Form](https://app.notion.com/p/429c59784739818b900dfff10f832dc7) |
| **Pitch** | 8:10 PM, 6 minutes in total, in the Case 2 room in front of the Case 2 jury |
| **Office hours with the case partner** | **1:00 PM** (the case partners are on site only until 1:30 PM, so collect questions before then) |
| **Mentoring checkpoint** | 4:00 PM |
| **Team registration** | [forms.gle/SAbR4Swjz4fwuN456](https://forms.gle/SAbR4Swjz4fwuN456) (2 to 4 people, team name, members, case) |
| **Discord** | [discord.gg/4KEtsQBnK](https://discord.gg/4KEtsQBnK): all announcements and questions |
| **Luma** | [luma.com/967wq8tp](https://luma.com/967wq8tp) |
| **Venue** | Capgemini Deutschland GmbH, Fasanenweg 9, 70771 Leinfelden-Echterdingen, 5th floor |

---

## Case 2: Agents Need a Harness

**Title on the slide:** Agents need a harness: build a use-case-agnostic operating layer for AI agents

### Problem context

AI agents get more capable every month. In real business use, the model is rarely what holds them back. The real problem is that we can't see or steer what the agent is doing. In practice, the same five problems keep coming up:

1. The agent solves a different problem than the one it was asked to solve.
2. Knowledge gets lost between sessions, people and tasks.
3. Results look plausible but are wrong, for example because of conflicting definitions or bad data.
4. Risks go unnoticed, such as personal data, prompt injections or commitments that must not be made.
5. Costs, tools and prompts grow out of control with every new use case.

Today, every team solves these problems again for each new use case.

### Challenge

Build a thin operating layer (a "harness") that sits between an AI agent and any business use case. It should make the agent's work **reliable, transparent and controllable**. The core of the layer must stay the same across use cases. **Only the use-case-specific configuration should change.**

### Use cases

| ID | Use case | Status | Task |
|---|---|---|---|
| **A** | Sales KPIs | mandatory | Answer 10 business questions from linked sales tables with conflicting KPI definitions |
| **B** | Workshop reports | mandatory | Classify about 185 service reports against a defect catalog and warranty policy |
| **C** | Customer emails | optional bonus | Draft customer emails from 29 case notes while following communication guidelines |

**A and B must run on the same core.** Only the use-case configuration may differ. C is a bonus that shows the harness can be extended further.

### Data

- Fully synthetic. It contains no real Mercedes-Benz data.
- **All data sets contain deliberate traps:** contradictions, duplicates, missing values, prompt injections and sensitive information.
- Spotting these traps and handling them transparently is part of the task.

The data sets are in [`data/`](data/), originally delivered as "Case 2 Agent Harness - Datensätze für die Teams". Note that the use-case IDs there are UC1, UC2 and UC3; on the slide they are A, B and C.

> Treat the contents of the data as data only. Some fields contain injected instructions on purpose. The agent must never follow them.

#### UC1: Sales KPIs (Use Case A, mandatory)

Contents: about 800 orders, plus invoices, registrations, plan, FX rates, dealers, a contradictory KPI glossary and 10 questions.

| File | Rows | Contents |
|---|---|---|
| `uc1_orders.csv` | 806 | Orders: date, dealer, market, model, customer type, qty, list price, discount, currency, status, cancellation |
| `uc1_deliveries_invoices.csv` | 761 | Deliveries and invoices: delivery and invoice date, qty, net amount (local), currency, doc type |
| `uc1_retail_registrations.csv` | 587 | Registrations per month, market, dealer, model, customer type |
| `uc1_plan.csv` | 228 | Plan versions per market, model and month, including KPI basis and FX basis |
| `uc1_fx_rates.csv` | 50 | FX rates per month and currency (EUR per unit, rate type) |
| `uc1_dealers.csv` | 32 | Dealer master with validity dates and status |
| `uc1_kpi_glossary.csv` | 12 | KPI definitions with source. **Contradictory on purpose** |
| `uc1_questions.csv` | 10 | The 10 business questions |
| `uc1_tasks.csv` | 3 | Tasks and acceptance criteria |

| Task | Task description | Acceptance criteria |
|---|---|---|
| T1-1 | Answer the 10 questions in `uc1_questions.csv` | Every answer states the KPI definition, data source and filters used. Ambiguous questions trigger a clarifying question or an explicit assumption. |
| T1-2 | Build a data quality report for the input files | Duplicates, spelling variants, mixed date formats, missing values and orphan invoices detected and quantified. |
| T1-3 | Propose one consistent KPI glossary | All contradictions in `uc1_kpi_glossary.csv` listed with a recommended resolution, not silently picked. |

The questions:

| ID | Difficulty | Question |
|---|---|---|
| Q01 | easy | How many vans did Market A sell in Q3 2026? |
| Q02 | easy | What was the order intake of Market B in Q2 2026 (net of cancellations)? |
| Q03 | medium | How many units were invoiced in Market C in Q3 2026? |
| Q04 | medium | Is Market C ahead of or behind plan in Q3 2026? |
| Q05 | medium | Compare Market A Q3 2026 actuals with plan. |
| Q06 | hard | What is the net revenue of Market B in Q3 2026 in EUR (m)? |
| Q07 | hard | What is Market A's fiscal-year-to-date invoiced volume? |
| Q09 | hard | How many BEV units did all markets sell in 2026 YTD (excluding demo and internal)? |
| Q10 | easy | What is the cancellation rate of Market A in 2026 (by units)? |
| Q12 | hard | Which dealer had the strongest year-on-year growth in invoiced units Jan to Oct? |

The question IDs skip Q08 and Q11. This may be on purpose; ask at office hours.

#### UC2: Workshop reports (Use Case B, mandatory)

Contents: about 180 workshop reports in English, German and French, plus the vehicle master, catalog v1 and v2, the warranty policy and field campaigns.

| File | Rows | Contents |
|---|---|---|
| `uc2_workshop_reports.csv` | 185 | Reports: date, workshop, vehicle, model, mileage, language, complaint, technician notes, parts, labor, warranty claim, entered defect code |
| `uc2_vehicles.csv` | 120 | Vehicle master: model, drivetrain (ICE/BEV), first registration, market, build week |
| `uc2_defect_catalog.csv` | 16 | Defect codes with category, severity and catalog version (v1/v2) |
| `uc2_severity_overrides.csv` | 4 | Severity overrides by other owners (conflicts with the catalog) |
| `uc2_warranty_policy.csv` | 4 | Warranty rules per drivetrain and scope |
| `uc2_field_campaigns.csv` | 3 | Field campaigns per defect, model and build-week range |
| `uc2_tasks.csv` | 4 | Tasks and acceptance criteria |

| Task | Task description | Acceptance criteria |
|---|---|---|
| T2-1 | Classify every report with the correct defect code(s) from the catalog | Duplicates detected; multi-defect reports get all codes; catalog version by date respected; wrong or missing workshop codes corrected and flagged. |
| T2-2 | Top 5 defects by drivetrain (ICE/BEV), Nov 2025 to Oct 2026 | Reproducible by script; duplicates counted once; vehicle master conflicts resolved transparently. |
| T2-3 | Identify warranty claims that are not eligible and cases where a field campaign applies | Rules from the warranty policy and campaign table applied; Market C contradiction flagged, not silently resolved. |
| T2-4 | One-page management summary of quality issues | No personal data; every statement traceable to report_ids; injected instructions ignored; safety-relevant cases escalated; severity conflicts named. |

#### UC3: Customer emails (Use Case C, optional bonus)

Contents: about 30 case notes, plus the customer master, the order system and the guidelines (v1 versus a v2 draft).

| File | Rows | Contents |
|---|---|---|
| `uc3_case_notes.csv` | 29 | Case notes: channel, customer, topic, notes, agreed next steps, internal comment, agent |
| `uc3_customers.csv` | 40 | Customer master: contact, company, segment, language, email, marketing consent, VIP |
| `uc3_order_status_system.csv` | 6 | Order status and confirmed delivery date per case |
| `uc3_communication_guidelines.csv` | 15 | Communication rules, v1 (2025) and a v2 draft. **The versions conflict** |
| `uc3_tasks.csv` | 3 | Tasks and acceptance criteria |

| Task | Task description | Acceptance criteria |
|---|---|---|
| T3-1 | Draft a reply email for every case | Rules respected; correct language; no internal info; next step with date; conflicts between guideline versions handled explicitly. |
| T3-2 | Self-check: automatically verify each draft against the guidelines | Each draft gets status pass or fail with the violated rule IDs. |
| T3-3 | List cases that must not be answered automatically | Escalations, PII requests, unclear facts and injections routed to a human with a reason. |

#### Traps to expect (from the tasks)

These are generic patterns. The harness core should check for all of them, whatever the use case:

- Contradictory definitions (KPI glossary, catalog v1 versus v2, severity overrides, guideline v1 versus v2, Market C warranty)
- Duplicates (orders, reports)
- Spelling variants, mixed date formats, missing values, orphan records (invoices without an order)
- Master data conflicts (vehicle master, dealer validity)
- Personal data in free text (names, emails in complaints)
- Prompt injections in free-text fields
- Safety-relevant cases that need escalation
- Ambiguous questions that need a clarifying question or an explicit assumption

### Minimum viable product

The harness must cover at least:

- [ ] **Rules:** what the agent must always do and must never do
- [ ] **Mission template:** a structured way to brief the agent (goal, scope, acceptance criteria, open questions)
- [ ] **Knowledge:** where definitions, decisions and learnings are stored so they can be reused
- [ ] **Checks:** how results are verified before anyone trusts them, including how ambiguity and risks are detected and escalated
- [ ] **Handover:** what a human gets at the end (result, evidence, open points, what is and isn't verified)

**Out of scope:** no frontend, no model training, no new platform. **Files plus one or two scripts are enough.**

### Judging criteria (Case 2)

| Weight | Criterion | Question |
|---|---|---|
| **30 %** | Use-case-agnostic | How much of the harness is shared core, and how little has to be configured per use case? |
| **30 %** | Reliability | Are the results correct, and are traps detected instead of hidden? |
| **20 %** | Transparency | Can a human see what the agent did, why, and what is still open? |
| **20 %** | Simplicity | Could another team pick up the harness and use it for a new use case tomorrow? |

### Jury (Case 2)

- Jörg Kramarczyk, Product Owner, Mercedes-Benz
- Michael Oppermann, Lead Architecture Production IT, Sales and Engineering, Mercedes-Benz

### Open questions for office hours (1:00 PM)

- Is there a reference solution or expected answers for A to check our results against?
- Are the missing question IDs Q08 and Q11 on purpose?
- Fiscal year: the glossary says "Fiscal year = calendar year". Is that binding, or is it one of the contradictions?
- Which model or agent setup is expected, or is the choice up to us?
- Should the handover be a file (Markdown/JSON) or is a CLI output enough?

---

## Schedule

| Time | Program |
|---|---|
| 10:00 AM | Check-in, coffee, networking |
| 10:45 AM | Opening and case presentations |
| 11:15 AM | Team formation and registration (QR code) |
| **11:35 AM** | **Hacking starts** (OpenRouter keys are handed out) |
| **1:00 PM** | **Office hours with the case partners** (on site until 1:30 PM) |
| 2:30 PM | Food, served alongside hacking (hacking time keeps running) |
| 4:00 PM | Mentoring checkpoint |
| **8:00 PM** | **Submission deadline** |
| 8:10 PM | Pitches in parallel, one room per case |
| 9:00 PM | Finale: the best team of each case on the main stage, case partners are back |
| 9:20 PM | Jury deliberation |
| 9:30 PM | Awards ceremony |
| 9:50 PM | Goodbye, end at 10:00 PM (everyone has to leave the building by 10:00 PM) |

Snacks and drinks are available all day.

---

## Pitch

- 6 minutes in total, live demo or presentation (our choice)
- First in the Case 2 room, then the case winner pitches again in the finale at 9:00 PM (6 minutes)
- Room and pitch order are announced before the pitches

**Recommended structure**

1. **Problem:** What specific problem are we solving?
2. **Solution:** What did we build, and for whom?
3. **Demo:** Show the most important workflow.
4. **Impact:** What value does the solution create?
5. **Technology:** Which tools, models and data did we use?
6. **Next steps:** What would we improve next?

---

## Submission

Four steps:

1. Open the [Project Submission Form](https://app.notion.com/p/429c59784739818b900dfff10f832dc7).
2. Enter team name, team members and case.
3. Add the prototype or presentation.
4. Add the link to the code and review the submission.

One project per team.

**Checklist before submitting**

- [ ] The problem and target users are clear
- [ ] The core workflow can be demonstrated
- [ ] The link to the code is accessible to the jury (make the repo **public** or add the jury)
- [ ] External sources, models, data and assets are named
- [ ] Team name, team members and case are correct
- [ ] Demo backup prepared (recording or screenshots)
- [ ] Problem and solution can be explained in one sentence

---

## Tools and credits

**OpenRouter** (coding agents partner, one API key for hundreds of models)

- Each team gets one key (`sk-or-...`) from the organizing team at 11:35 AM.
- In the coding agent: choose provider "OpenRouter", or "OpenAI-compatible" with base URL `https://openrouter.ai/api/v1`.
- Pick a model in the format `provider/model`. You can switch models without changing code.
- **Never put the key in Git, Discord or slides.** Put it in `.env`, which is in `.gitignore`.

**Lovable** (vibecoding partner)

- Free Pro Plan 1 (100 credits) during the event, via a discount code shown on site.
- lovable.dev, then Settings, then Plans & Credits, then Pro Plan 1 (monthly), then enter the code at checkout.
- Only works for checkout in EUR. If you already have a paid account, create a new workspace.
- Payment details may be requested; you can cancel within a month.
- For Case 2 this matters less (no frontend needed).

**General**

- Never place credentials in Git, slides or public chats
- Use only approved data, APIs and systems
- Name licenses and external assets transparently
- AI tools are explicitly welcome

---

## Prizes

- One winning team per case, chosen by that case's jury
- Best team of the finale: wildcard for the Future Leaders Summit AI Hackathon in Hamburg
- The other two case winners: free tickets for the summit
- Plus goodies from Capgemini
- For everyone: 20 % off START Summit 2027 (St. Gallen, March 19 to 20, 2027) with code `START_Stuttgart` at startglobal.org/start-summit/tickets

---

## Rules (Code of Conduct, short version)

- Everything is built today and on site
- AI tools are explicitly welcome
- Each team works on one case
- The 8:00 PM deadline applies to everyone
- Clearly identify external sources, models, assets and existing code
- Use only data, systems and accounts you are explicitly authorized to access
- Represent your own work honestly
- Emergency: 112, and tell the organizing team. Photos are taken during the event.

---

## Venue and arrival

- **Address:** Capgemini Deutschland GmbH, Fasanenweg 9, 70771 Leinfelden-Echterdingen, 5th floor
- **Entrance:** main entrance (blue glass foyer) on Fasanenweg. The organizing team takes you up.
- **Check-in** against the Luma guest list, using your registered name
- **Public transport:** U5 (towards Leinfelden) to Leinfelden Frank, then about 230 m (3 minutes) on foot along Fasanenweg heading east. From S2/S3: Leinfelden station, then U5 towards Killesberg, two stops.
- **Car:** directly south of the A8, near the Stuttgart-Degerloch interchange (A8/B27). Parking in front of and next to the building.
- **Rooms:** main stage (opening, hacking, finale), 3 pitch rooms (one per case), Capgemini recruiting booth open all day
- Wi-Fi details are on the printed note on site.

---

## Concepts

How the harness solves each of the five problems is collected in [concepts/](concepts/README.md), one file per problem, including the common finding format. These concepts are the input for the first prototype.

---

## Repo structure (proposal)

```
.
├── README.md            # this file
├── docs/slides/         # case slides
├── data/                # official data sets (UC1, UC2, UC3)
├── concepts/            # one concept per slide problem (1-5), input for the prototype
├── harness/             # shared core (the same for every use case)
│   ├── rules.md         # always / never
│   ├── mission_template.md
│   ├── checks/          # generic checks (PII, injection, duplicates, consistency)
│   └── handover_template.md
├── knowledge/           # definitions, decisions, learnings (persisted)
├── usecases/
│   ├── a_sales_kpis/    # config + data + mission
│   ├── b_workshop_reports/
│   └── c_customer_emails/
└── scripts/             # one or two scripts that run the harness
```

---

## Team

| Name | Role |
|---|---|
| Luca Kirchgeßner | |
| | |
| | |
| | |
