# Agents Need a Harness: Case 2

START Stuttgart x Capgemini AI Hackathon, Saturday, December 5, 2026

We are working on **Case 2: Agents Need a Harness**. The case partner is Mercedes-Benz Vans (Jörg Kramarczyk).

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

- Where do we get the data sets for A, B and C (repo, download, USB)?
- Is there a reference solution or expected answers for A to check our results against?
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

## Repo structure (proposal)

```
.
├── README.md            # this file
├── docs/slides/         # case slides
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
