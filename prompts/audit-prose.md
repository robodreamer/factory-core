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
4. **Prove what earns its place, where you can.** For a rule or skill whose value is unclear, compare agent runs with and without it on one or two representative tasks with an objective rubric, using fresh runs on commits that differ only in the text under test. Decide the keep or drop rule before running. If an eval is not practical, say so and keep the text until the owner decides.
5. **Open a PR** with the changes and an Evidence Bundle. List what was deleted, what moved into a check, and what was kept and why.
6. **Turn recurring failures into checks**, not new prose.

## Prune instructions already enforced by checks

Choose the earliest enforceable point: architecture or types first, then checks the agent runs locally while editing, then CI, and only then review or prose.

1. Run `python3 scripts/prune_skills.py` in the core. For an adopting repository, run the same script with `--root <repo>` followed by its agent-facing Markdown files or directories, relative to that root.
2. Review each `REVIEW` line: it mentions a check, but may only explain how to run it. These lines are never removed automatically. Also look for instructions that repeat checks without naming them.
3. When a check enforces an entire instruction, confirm the check is active and fails on a violation. Keep any rationale or exception the check cannot express as a separate sentence. Mark the remaining redundant paragraph or list item by putting an annotation on the line directly above it:

```markdown
<!-- enforced-by: tests/test_layers.py -->
- Keep the user interface from importing the storage layer.
```

4. Remove the marked instructions with `python3 scripts/prune_skills.py --apply` (plus the same root and paths) and include the deletion in the prose-audit PR. The script refuses to change any file if a referenced check is missing. `python3 scripts/prune_skills.py --check` fails while marked instructions remain.
5. When adding a check, run this pass in the same PR. Before removing or weakening a check, restore any instruction that the check had replaced, or replace the check with an equivalent one.

Keep the remaining skills focused on decisions that need judgment: design principles, project goals and evaluating new ideas.

## Rules
- This audit proposes changes; it does not merge them. Edits to the core's own rules and gates are always-human (`review/risk-tiers.md`).
- Never delete a rule that a gate, template or policy check requires without updating that check in the same PR and saying so.
- Keep required policy text (for example the delegated-merge rules and the work boundary) unless the owner decides otherwise.
- Keep everything generic: no company details.
