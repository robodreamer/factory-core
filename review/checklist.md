# Review Checklist

Used by both the reviewer agent (shadow mode) and human reviewers. Always read the **plan**, the **diff**, the **surrounding code** and the **PR Evidence Bundle** together.

## 1. Intent and plan alignment
- [ ] Does the diff match the stated intent and the approved plan?
- [ ] Are there unrelated drive-by edits, unrequested behavior changes, API breaks or other scope creep?

## 2. Gates
- [ ] Did all required local gates and CI run and pass on the latest commit?
- [ ] Are there new lint ignores, skipped tests or weakened assertions without a stated reason?
- [ ] Does the change add prose (a rule, skill, prompt or doc line) where a check, type, script or generator could enforce the same thing? If so, say why prose is the right form.

## 3. Evidence bundle
- [ ] Is every section of the Evidence Bundle filled out (`review/evidence-bundle.md`)?
- [ ] Does the evidence actually prove the change works (test output, sim run, plot or screenshot), rather than just asserting it?
- [ ] Was the behavior checked empirically (the code was run and the output read), and not only by reading the diff or by another agent's opinion?
- [ ] If the plan named a success measure, does the evidence show it (before and after, or the passing check)?
- [ ] If the change claims to improve a measured result, does the evidence give the baseline, its spread over repeated runs, and the same method before and after (`prompts/measure-against-baseline.md`)?
- [ ] If the repository has `.factory/verification.md` and the PR changes commands, entry points or features, was the guide updated in the same PR or is the gap stated?
- [ ] Is `Not verified` honest about hardware, environment or edge-case gaps?
- [ ] For hardware-dependent changes, does it say what was checked only in simulation?
- [ ] For a PR handed off by another bot or agent: were the gates re-run by the receiving agent (not copied), and does the bundle say which of the author's claims were re-verified?

## 4. Risk tier and always-human triggers
- [ ] Is the risk tier accurate per `review/risk-tiers.md`, rounded up when unsure?
- [ ] Does the diff touch any always-human path (release/publish scripts, credentials, CI/deploy config, safety limits)?

## 5. Tests and reuse
- [ ] If this is a bug fix, is there a regression test that would have caught the bug?
- [ ] Is the fix at the root cause, rather than a quick fix or workaround that later agents could copy?
- [ ] If the PR adds a check in response to a mistake, does the Evidence Bundle show that the check fails on a real past mistake (or a minimal reproduction), and is the rule-to-enforcement table updated?
- [ ] Did the change duplicate an existing helper or pattern instead of reusing it?
- [ ] Does it respect the repository's architectural boundaries?
- [ ] Are public interfaces, units, frames or invariants clear and tested?

## 6. Private-context hygiene
- [ ] Are the diff, commit messages and PR text free of local paths, private integration details, credentials, branch-cleanup logs and customer- or company-specific notes?

## 7. Output format (shadow review)
Post the review as a **comment on the pull request**, never only in chat. The gate `scripts/check_shadow_review.py` (CI workflow `shadow-review.yml`) fails a PR that has no structured shadow review comment from a trusted author (repository owner, member or collaborator), or whose newest shadow review blocks the merge.

A shadow review comment has:
- **A marker heading** at level 1 to 3: `## Shadow review` (or `## Follow-up shadow review`), optionally followed by a qualifier such as `(reviewer pass, shadow mode)`.
- **Risk tier:** starts with `low` / `medium` / `high` / `always-human`, then why
- **Always-human triggers:** `none`, or which ones (must agree with the tier: any trigger means `always-human`)
- **Verdict:** starts with `APPROVE (shadow)` or `CHANGES REQUESTED (shadow)`. Only an approving verdict passes the gate, and a human still decides the merge.
- **Findings:** concrete, file-referenced issues only (no nitpicks that belong in a linter), or `none`. Base findings on running the change and reading the evidence, not on rounds of abstract critique.
- **Suggested gate:** (optional) if a finding could repeat, name the deterministic check that would catch it next time

Write each field as `**Label:** text` (a list bullet is fine) or as a heading such as `### Findings`. Fields, headings and markers inside code fences, HTML comments and quotes are ignored. The newest shadow review comment decides, so after `CHANGES REQUESTED (shadow)` and a fix, post a follow-up shadow review. Comments from other authors never count.

Template (placeholders in angle brackets fail the gate until replaced):

```markdown
## Shadow review (reviewer pass, shadow mode)

Reviewed <plan or issue>, the diff at <commit sha> and the PR Evidence Bundle against review/checklist.md and review/risk-tiers.md.

**Risk tier:** <low, medium, high or always-human>, and why
**Always-human triggers:** <none, or which ones>
**Verdict:** <APPROVE (shadow) or CHANGES REQUESTED (shadow)>. Human sign-off is required; the reviewer never merges.

### Checklist
<one line per section 1 to 6: pass, or what failed>

### Findings
<concrete, file-referenced findings, or none>

### Suggested gate
<deterministic check that would catch a repeat, or none>
```

Check a draft before posting it, post it, then re-run the PR check (it reads the comments live):

```bash
python3 scripts/check_shadow_review.py --body-file review.md
gh pr comment <number> --body-file review.md
gh run rerun <run-id>    # the failed shadow-review run
```
