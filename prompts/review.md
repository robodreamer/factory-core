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
6. Write the shadow review in the output format from `review/checklist.md` (section 7): a `## Shadow review` heading, then risk tier, always-human triggers, verdict, findings and suggested gate.
7. Check the draft with `python3 scripts/check_shadow_review.py --body-file review.md`, then post it as a comment on the PR with `gh pr comment <number> --body-file review.md`. A review left only in chat does not count: the `shadow-review` check fails until the PR has the comment.
8. Re-run the failed `shadow-review` check (`gh run rerun <run-id>`) and report the comment link and the green run to the owner. If the verdict is `CHANGES REQUESTED (shadow)`, the check stays red until a follow-up shadow review approves.
9. After the human decides (merge, reject or request changes), append one row to `log/shadow-agreement.md` (newest shadow verdict and tier next to the human decision) and update its current rate. If they disagree, also add a `log/mistakes.md` entry.

## Rules
- Shadow mode: the reviewer never merges and never replaces human sign-off.
- The review lives on the PR as a comment, written in the section 7 format, so the gate can check it. Only comments from the repository owner, members and collaborators count.
- After new commits or a `CHANGES REQUESTED (shadow)` verdict, post a follow-up shadow review; the newest one decides.
- Report concrete, file-referenced findings. Leave style nits to linters.
- If the human reviewer later disagrees with the shadow review, the disagreement is logged in `log/mistakes.md`, and every human decision, agreeing or not, is recorded in `log/shadow-agreement.md`.
