# Review Checklist

Used by both the reviewer agent (in shadow mode or active mode) and human reviewers. Always read the **plan**, the **diff**, the **surrounding code**, and the **PR Evidence Bundle** together.

## 1. Intent and scope
- [ ] Does the diff match the stated intent and plan without unrelated drive-by edits?
- [ ] Are there any unrequested behavior changes, API breaks, or scope creep?

## 2. Gates and verification
- [ ] Did all required local and CI gates run and pass on the latest commit?
- [ ] Are there any new lint ignores, skipped tests, or weakened assertions?
- [ ] If this is a bug fix, is there a regression test that would have caught the bug?

## 3. Code quality and reuse
- [ ] Did the change duplicate an existing helper or pattern instead of reusing it?
- [ ] Does it respect the repository's architectural boundaries (e.g., solver core vs. thin examples)?
- [ ] Are public interfaces, units, frames, or invariants clear and tested?

## 4. Evidence and risk
- [ ] Does the Evidence Bundle actually prove the change works (test output, sim run, plot, or screenshot), rather than just asserting it?
- [ ] Is "Not verified" honest about hardware, environment, or edge-case gaps?
- [ ] Is the Risk Tier accurate per `review/risk-tiers.md` (rounded up when unsure)?
- [ ] Does the diff touch any **Always-human** path?

## 5. Output format (shadow review)
Post a concise review comment with:
- **Risk tier:** `low` / `medium` / `high` / `always-human` (and why)
- **Verdict:** `APPROVE (shadow)` / `CHANGES REQUESTED (shadow)`
- **Findings:** Concrete, file-referenced issues only (no nitpicks that belong in a linter)
- **Suggested gate:** If a finding could repeat, name the deterministic check that would catch it next time.
