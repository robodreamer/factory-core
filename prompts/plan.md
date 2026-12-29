# Prompt: Plan

Use this to scope an idea, feature, bug or `factory`-labeled issue into a crisp plan before any code changes.

## Inputs
- The request (issue text, bug report or idea).
- `factory-core/AGENTS.md` and the target repo's local `AGENTS.md` (and local context file, if any).
- `review/risk-tiers.md` and `review/evidence-bundle.md`.

## Steps
1. Read `factory-core/AGENTS.md`, then the repo's local `AGENTS.md`. Note local commands, gotchas and definition of done.
2. **Restate the goal.** Before planning, write in your own words what the request is trying to achieve and what problem it solves. If the restatement and the request could disagree, list it under **Open questions** instead of guessing.
   If the target repo has project design principles or goals in `.factory/project/`, evaluate the request with [skills/empirical-research.md](../skills/empirical-research.md) and tie the plan's success measure to the relevant project and subsystem goals.
3. Read the code around the requested change. Reuse existing helpers instead of planning new ones.
4. Write the plan:
   - **Intent:** one sentence on what this change achieves and why.
   - **Success measure:** how success will be shown with a number, an output or an artifact that can be checked (for example a before and after measurement, a failing test that then passes, a plot). Vague goals such as "faster" or "cleaner" need a measurable form.
   - **Scope:** what is in scope, and what is explicitly out of scope.
   - **Files:** files to read and files expected to change.
   - **Approach:** the smallest clean change that satisfies the intent.
   - **Tests:** tests to add or update (a regression test is required for any bug fix).
   - **Gates and evidence:** which commands, tests, sim runs, plots or screenshots will prove it works.
   - **Risk tier:** `low`, `medium`, `high` or `always-human`, with the reason. Round up when unsure.
   - **Open questions:** anything that needs a human decision before implementation.

## Exit
The plan is grounded in the repo's rules, fits on one screen, and names how success will be verified. For non-trivial or higher-risk changes, get human approval of the plan before implementing.
