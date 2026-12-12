# Prompt: Implement

Use this to implement an approved plan on a branch.

## Inputs
- The approved plan.
- `factory-core/AGENTS.md` and the target repo's local `AGENTS.md`.

## Steps
1. Create a dedicated branch from the default branch, named for the change.
2. Implement the smallest clean change that satisfies the plan. Do not add unrelated refactors or drive-by edits.
3. Reuse existing helpers and follow the repo's architectural boundaries.
4. Add or update tests. A bug fix must include a regression test that fails before the fix and passes after.
5. Do not add escape hatches (`noqa`, `type: ignore`, skipped tests) without a stated reason.
6. Keep private-context hygiene: no local paths, credentials, private integration details or company-specific notes in code, comments or commits.
7. Run the repo's local verification command and fix what it reports.
8. Commit in small, clear commits and push the branch.

## Exit
The branch implements the plan, tests are added, and the local verification command passes. Continue with `prompts/fix-to-green.md`.
