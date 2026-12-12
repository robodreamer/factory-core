# Prompt: Shadow Review

Use this for a separate review pass, run apart from the implementing agent, before human sign-off.

## Inputs
- The approved plan (or the issue, if there is no written plan).
- The PR diff and the surrounding code.
- The PR Evidence Bundle.
- `review/checklist.md` and `review/risk-tiers.md`.
- CI status on the latest commit.

## Steps
1. Read the plan and intent first, then the diff, then the surrounding code.
2. Compare the Evidence Bundle with the diff and CI results. Check that claims are backed by output.
3. Go through every item in `review/checklist.md`.
4. Assign the risk tier per `review/risk-tiers.md`, rounding up when unsure, and check for always-human triggers.
5. Check private-context hygiene in the diff, commits and PR text.
6. Write the shadow review in the output format from `review/checklist.md`: risk tier, always-human triggers, verdict, findings, suggested gate.

## Rules
- Shadow mode: the reviewer never merges and never replaces human sign-off.
- Report concrete, file-referenced findings. Leave style nits to linters.
- If the human reviewer later disagrees with the shadow review, the disagreement is logged in `log/mistakes.md`.
