# PR Evidence Bundle

Every PR arrives with this bundle filled out. Review looks at proof first, then the diff. Collaborators' PRs use the same template, the same gates and the same risk tiering.

Copy the sections below into the PR description (see `adapters/template/.github/pull_request_template.md`).

```markdown
## Intent
One sentence: what this change is for, and the issue or plan it follows.

## What changed
Files and behavior, in plain words. Call out anything outside the plan.

## Gates run
Commands run and results: lint, types, tests, docs, repo-specific checks
(for example `pixi run verify-agent`), and CI status on the latest commit.

## Evidence
Test output, sim run, plot or screenshot that shows it works.
For hardware-dependent changes: what was verified in simulation or on a
bench, what needs the real hardware, and what remains unverified.

## Risk tier
low / medium / high / always-human, and why. Round up when unsure.
Name any always-human trigger the diff touches.

## Not verified
What was not checked, and why.
```

## Rules

- The bundle is checked by `scripts/check_evidence_bundle.py` (CI workflow `evidence-bundle.yml`): all six headings, filled out, with a valid risk tier. See `adapters/template/AGENTS.md` for how a repository opts in.
- Every section is required. Write "none" or "not applicable" with a reason rather than leaving a section empty.
- Evidence means output, not assertions. "Tests pass" is weaker than the command and its result.
- `Not verified` is expected to be honest, not empty. Hidden gaps are worse than stated ones.
- Hardware-dependent changes must say which parts were checked only in simulation.
- If the repository's adapter has a CI parity table, `Gates run` reports one result line for each local-only gate in it (the command and its result, or "not run" and why). CI status alone does not cover a gate that runs only locally.
