# Prompt: Audit Agent-Facing Prose

Use this to shrink the rules, skills, prompts and docs that agents read, and to move enforceable rules into checks. Run it when the weekly self-improve pass flags prose growth, when a new model or provider is adopted, or on a schedule the owner chooses.

## Inputs
- `factory-core/AGENTS.md`, `review/`, `prompts/`, `intake.md`, the adapter template, and the target repo's local `AGENTS.md` and context files.
- The correction-to-gate ladder in `AGENTS.md`.
- `review/risk-tiers.md`.

## Steps
1. **Inventory.** List every agent-facing text file with its size: root rules, skills, prompts, review files, templates and architecture or spec docs.
2. **Classify each claim** into one of:
   - **Restates code, types or a check that already exists.** Candidate to delete.
   - **Mechanically enforceable.** Candidate to become a lint rule, type, import ban, test or CI check. Move it there first, then delete the prose.
   - **Irreducible judgment.** Candidate to keep, only if it is short.
3. **Propose, do not apply silently.** Write the proposed deletions, shrinks and new checks as one plan. Say for each item which step of the correction-to-gate ladder it moves to.
4. **Prove what earns its place, where you can, with a with/without comparison.** For surviving prose whose value is unclear:
   1. Pick one or two representative real tasks from the repository, each with an objective rubric or automated checks.
   2. Decide the keep-or-drop rule **before** running anything, for example: drop the text unless runs with it beat runs without it by a stated margin, with no check regressions.
   3. Run fresh, separate runs for each condition, on commits that differ only in the text under test, with the same model, prompt and settings. Use at least three runs per condition where cost allows:
      - **With:** the current instructions and skills.
      - **Without:** the same files with the text under test removed.
   4. Check the run transcripts for what the agent actually read, and for leaks between runs (shared branches, earlier outputs, git history that reveals the condition).
   5. Grade the results without knowing which condition produced them: strip branch names, commit ids and agent notes before grading.
   6. Compare medians and the spread across runs, apply the rule decided in step 2, and report the scorecard with sizes before and after.
   If a comparison is not practical, say so and keep the text until the owner decides. Repeat the comparison when the model or provider changes, because a rule that helped one model may not help the next.
5. **Open a PR** with the changes and an Evidence Bundle. List what was deleted, what moved into a check, and what was kept and why.
6. **Turn recurring failures into checks**, not new prose.

## Rules
- This audit proposes changes; it does not merge them. Edits to the core's own rules and gates are always-human (`review/risk-tiers.md`).
- Never delete a rule that a gate, template or policy check requires without updating that check in the same PR and saying so.
- Keep required policy text (for example the delegated-merge rules and the work boundary) unless the owner decides otherwise.
- Keep everything generic: no company details.
