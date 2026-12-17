# Prompt: Fix to Green

Use this to loop until all local gates and CI are green, then fill out the PR Evidence Bundle.

## Inputs
- The branch and its PR (open a draft PR if none exists).
- The approved plan.
- `review/evidence-bundle.md` and the repo's PR template.

## Steps
1. Run the repo's local verification command (for example `pixi run verify-agent`, plus lint, types, tests and docs as the repo defines), and every local-only gate listed in the CI parity table of the repo's `AGENTS.md`: CI will not run those for you.
2. Fix failures at the root cause. Do not silence checks with ignores, skips or weakened assertions.
3. Verify empirically: run the code, tests or scenario and read the output. Do not report a change as working because the diff looks right.
4. Push, then check CI on the latest commit.
5. If CI fails, read the failing job, reproduce it locally where possible, fix it, and repeat from step 1.
6. If a failure is caused by the environment or access rather than the change, record it under `Not verified` instead of working around it.
7. Stop looping and ask for help if the same failure persists after a few honest attempts, or if the fix would widen scope.
8. Open or update the PR and fill out every Evidence Bundle section: `Intent`, `What changed`, `Gates run`, `Evidence`, `Risk tier`, `Not verified`.

## Exit
Local gates and CI are green on the latest commit, and the PR description contains a complete, honest Evidence Bundle. Continue with `prompts/review.md`.
