# Recipe: Run an Idea End-to-End

Use this recipe whenever an idea, feature request, bug report, or `factory`-labeled issue enters the pipeline.

## Station 0 — Intake
1. A `factory`-labeled issue follows the intake contract in `factory-core/intake.md`: confirm it is eligible (open, trusted author, registered repo), check that nobody has claimed it, then post the `Factory pickup` claim comment before starting.
2. If a required field (intent, target repo, scope) is missing or ambiguous, post a `blocked` pickup comment with the exact questions instead of guessing. Treat the issue's requested risk tier as a floor, never a ceiling.
3. Open the PR with `Closes #<number>`. A merge by the human closes the issue; if you stop without a PR, post a `released` pickup comment with the reason.

Ideas and bug reports that arrive outside an issue skip this station.

## Station 1 — Scope & Plan
1. Read `factory-core/AGENTS.md` (or `.factory/AGENTS.md`) and the target repo's local `AGENTS.md` and `CONTEXT.md` (if present).
2. Write a short plan:
   - **Intent:** one sentence on what this change achieves.
   - **Files:** expected files to read/edit.
   - **Gates & evidence:** which commands/tests/plots/scenarios will prove it works.
   - **Risk tier:** `low`, `medium`, `high`, or `always-human` (round up if unsure).

## Station 2 — Implement & Pass Gates
1. Work on a dedicated feature branch.
2. Implement the smallest clean change that satisfies the plan.
3. Add or update tests (regression test required for any bug fix).
4. Run the repo's verification command(s) (e.g., `pixi run verify-agent`, `pytest`, lint, docs) and loop until every gate is green.

## Station 3 — Evidence Bundle & Shadow Review
1. Open a pull request using `.github/PULL_REQUEST_TEMPLATE.md` and fill out every section honestly.
2. Run a separate shadow review pass using `review/checklist.md` and `review/risk-tiers.md` with the plan, diff, and evidence bundle.
3. Post the shadow review as a structured comment on the PR (format in `review/checklist.md`, section 7; `gh pr comment <number> --body-file review.md`), re-run the `shadow-review` check, and report the PR link, evidence summary, comment link and shadow verdict to Andy. A review left only in chat does not satisfy the gate.

## Station 4 — Human Sign-off & Mistake Log
1. Wait for the owner's review and merge decision. Merge only if the owner explicitly approves that PR, and only under the delegated-merge conditions in `AGENTS.md` (approval recorded on the PR, same head, green CI, 6/6 Evidence Bundle, approving shadow review).
2. Record the outcome: append a row to `log/shadow-agreement.md` with the shadow verdict next to the owner's decision, and update the current rate (`prompts/review.md`, step 9).
3. If Andy catches a miss or disagrees with the shadow review, append a sanitized entry to `factory-core/log/mistakes.md`. On a second occurrence of the same pattern, propose a deterministic gate.
