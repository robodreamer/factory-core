# Review Checklist

Used by both the reviewer agent (shadow mode) and human reviewers. Always read the **plan**, the **diff**, the **surrounding code** and the **PR Evidence Bundle** together.

## 1. Intent and plan alignment
- [ ] Does the diff match the stated intent and the approved plan?
- [ ] Are there unrelated drive-by edits, unrequested behavior changes, API breaks or other scope creep?

## 2. Gates
- [ ] Did all required local gates and CI run and pass on the latest commit?
- [ ] Are there new lint ignores, skipped tests or weakened assertions without a stated reason?

## 3. Evidence bundle
- [ ] Is every section of the Evidence Bundle filled out (`review/evidence-bundle.md`)?
- [ ] Does the evidence actually prove the change works (test output, sim run, plot or screenshot), rather than just asserting it?
- [ ] Is `Not verified` honest about hardware, environment or edge-case gaps?
- [ ] For hardware-dependent changes, does it say what was checked only in simulation?

## 4. Risk tier and always-human triggers
- [ ] Is the risk tier accurate per `review/risk-tiers.md`, rounded up when unsure?
- [ ] Does the diff touch any always-human path (release/publish scripts, credentials, CI/deploy config, safety limits)?

## 5. Tests and reuse
- [ ] If this is a bug fix, is there a regression test that would have caught the bug?
- [ ] Did the change duplicate an existing helper or pattern instead of reusing it?
- [ ] Does it respect the repository's architectural boundaries?
- [ ] Are public interfaces, units, frames or invariants clear and tested?

## 6. Private-context hygiene
- [ ] Are the diff, commit messages and PR text free of local paths, private integration details, credentials, branch-cleanup logs and customer- or company-specific notes?

## 7. Output format (shadow review)
Post a concise review with:
- **Risk tier:** `low` / `medium` / `high` / `always-human`, and why
- **Always-human triggers:** none, or which ones
- **Verdict:** `APPROVE (shadow)` / `CHANGES REQUESTED (shadow)`
- **Findings:** concrete, file-referenced issues only (no nitpicks that belong in a linter)
- **Suggested gate:** if a finding could repeat, name the deterministic check that would catch it next time
