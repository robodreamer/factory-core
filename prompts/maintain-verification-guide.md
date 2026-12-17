# Prompt: Maintain the Project Verification Guide

Use this to keep a repository's `.factory/verification.md` and its feature map in step with the code. Run it when a PR changes behavior, commands, entry points or features, on a schedule the owner chooses, or when a verification step in the guide fails for a reason other than the change under test. Companion to `prompts/verification-guide.md`.

## Inputs
- `.factory/verification.md` and the repository's adapter `AGENTS.md`.
- The changes since the guide was last checked (git history, merged PRs).

## Steps
1. **Find what changed.** List changes since the guide was last updated that affect how the project is built, run, driven or observed, and any feature added, renamed or removed.
2. **Check the guide against the code.** For each command and path in the guide, confirm it still exists and works. For each feature map row, confirm the feature, the way to reach it and the proof still match.
3. **Run it once.** Follow the guide end to end for one mapped feature that changed, or for one representative feature if none changed. Record the evidence.
4. **Propose corrections.** Write the smallest set of edits that makes the guide true again: update commands, add new features, remove deleted ones. Do not rewrite parts that are still correct.
5. **Open one PR** with the corrections and an Evidence Bundle showing the run. If nothing drifted, report that and open no PR.

## Rules
- Keep the guide and the code in step in the same PR when a change makes the guide wrong, where practical.
- Never delete evidence from earlier runs to tidy up.
- Keep it generic: no local paths outside the repository, credentials or company details.
