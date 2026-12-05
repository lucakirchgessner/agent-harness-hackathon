---
description: Start a harness run for a use case (e.g. /mission uc1)
agent: harness
---
Start a harness run for the use case `$1`. Follow AGENTS.md, section "How a run works".

Step 1 is already done. The harness created the run and drafted the mission. This is its output:

!`python3 harness.py mission draft $1`

Continue from step 2:

2. Tell me briefly how you understood the mission: the goal, the tasks, and the most important traps the harness found in the data.
3. Ask me every question that is marked OPEN, with its options and your recommendation (one line of reasoning each).
   I make the final decision. Do not answer them yourself.
   If nothing is OPEN, say which decisions (D-IDs) and assumptions (A-IDs) apply, and go on to step 4.
4. After my answers: store each with `knowledge add`, then run `mission confirm`. I approve these commands.
   If you can not get an answer or an approval, stop and tell me exactly what I have to do.
5. Then work through all tasks, write `result.json`, run `python3 harness.py handover` and report the status.
   The rules in the mission's "Rules" section are binding. If something unclear comes up that the mission does not cover,
   ask me with `python3 harness.py ask` instead of choosing yourself.
