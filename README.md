# factory-core

Model-agnostic personal software factory rules, review checklists, risk tiers, prompts, and mistake log.

`factory-core` is a shared core of plain Markdown files that any coding agent can read, whichever model provider runs it. Each repository adopts it through a thin adapter that points at a pinned core version and adds only local rules, commands and gotchas. Every change goes through the same gates, arrives with an Evidence Bundle, is reviewed by risk tier, and every caught mistake feeds back into the core as a gate, a doc line or a cleanup.

## Directory map

```
factory-core/
  AGENTS.md                     # canonical rules every agent reads first
  VERSION                       # core version, pinned by adapters
  CHANGELOG.md                  # what shipped in each version, and the version bump rule
  README.md
  intake.md                     # intake contract for `factory`-labeled issues
  review/
    checklist.md                # what a reviewer (agent or human) checks
    risk-tiers.md               # low / medium / high / always-human
    evidence-bundle.md          # what a PR must show before review
  skills/
    design-principles.md        # template: durable principles for project decisions
    project-goals.md            # template: success measures for the project and subsystems
    empirical-research.md       # test new ideas against principles and goals with evidence
    calibrate-decisions.md      # compare agent and owner decisions before widening autonomy
  prompts/
    plan.md                     # scope a crisp plan
    implement.md                # implement the approved plan on a branch
    fix-to-green.md             # loop until local gates and CI are green
    review.md                   # shadow review pass
    run-idea.md                 # end-to-end recipe across the stations
    self-improve.md             # weekly pass: mistakes log to factory issues
    audit-prose.md              # audit agent-facing prose and move rules into checks
  log/
    mistakes.md                 # sanitized, generic mistake log
    shadow-agreement.md         # shadow verdict vs human decision, per PR
  scripts/
    prune_skills.py             # flag or remove instructions already enforced by checks
    check_docs.py               # docs, link, mistake-log and template checks (CI gate)
    check_commit_identity.sh    # author and committer email allowlist gate (CI gate)
    check_evidence_bundle.py    # PR Evidence Bundle gate: six sections, filled out (CI gate)
    check_shadow_review.py      # PR shadow review gate: structured review comment, approving verdict (CI gate)
  tests/
    test_decisions_and_pruning.py  # decision skill wiring and skill pruning tests
    test_check_docs.py          # unittest suite for the checker, incl. broken fixtures
    test_check_commit_identity.py  # unittest suite for the identity gate (temporary git repos)
    test_check_evidence_bundle.py  # unittest suite for the bundle gate and its workflow
    test_check_shadow_review.py    # unittest suite for the shadow review gate and its workflow
  .github/
    workflows/
      ci.yml                    # runs the checker and tests on pull requests and main
      evidence-bundle.yml       # reusable PR Evidence Bundle gate (workflow_call and pull_request)
      shadow-review.yml         # reusable PR shadow review gate (workflow_call and pull_request)
    ISSUE_TEMPLATE/
      factory.yml               # "Factory task" issue form: applies the `factory` label
  adapters/
    coordinated-projects.md     # optional layout: coordinator and specialized projects
    template/
      AGENTS.md                 # starter repo adapter with core version pin
      PULL_REQUEST_TEMPLATE.md  # v0.1 PR template (kept for reference)
      .github/
        pull_request_template.md  # ready-to-copy PR template with the Evidence Bundle
        ISSUE_TEMPLATE/
          factory.yml           # ready-to-copy "Factory task" issue form (identical to the core's)
```

## Intake

Work enters the pipeline as a GitHub issue labeled `factory`, written with the "Factory task" issue form (`.github/ISSUE_TEMPLATE/factory.yml`). The [intake contract](intake.md) (`intake.md`): the issue schema, how issues are discovered and claimed (so two agents never pick up the same one), the lifecycle from scope to close, and how a repository opts in. Bootstrap the label once per repository:

```bash
gh label create factory --repo <owner>/<repo> --color 1D76DB --description "Software factory pipeline intake" --force
```

## Local checks

Run from a clean checkout; CI runs these commands:

```bash
python3 scripts/check_docs.py
python3 -m unittest discover -s tests -v
```

The docs checker also guards the intake contract: the issue form must apply the `factory` label and match the schema in `intake.md`, and the adapter copy of the form must be identical to the core's.

CI also runs the commit identity gate when the `ALLOWED_COMMIT_EMAILS` repository variable is set (otherwise it warns that the gate is not enforced). Run it locally against a PR range with an allowlist of your own:

```bash
scripts/check_commit_identity.sh --allowed dev@example.com --range origin/main..HEAD
scripts/check_commit_identity.sh --config AGENTS.md --range origin/main..HEAD
```

It checks both the author and the committer email of every commit, case-insensitively, and fails on a missing or empty allowlist.

The PR Evidence Bundle gate checks that a PR description carries all six sections of `review/evidence-bundle.md`, filled out (the `evidence-bundle` workflow runs it on every PR in this repository):

```bash
python3 scripts/check_evidence_bundle.py --file pr_body.md
python3 scripts/check_evidence_bundle.py --env PR_BODY
```

The PR shadow review gate checks that the PR carries a structured shadow review comment (marker heading, risk tier, always-human triggers, verdict, findings; format in `review/checklist.md`, section 7) from a trusted author, and that the newest one has an approving verdict. The `shadow-review` workflow runs it on every PR in this repository:

```bash
python3 scripts/check_shadow_review.py --body-file review.md        # check a draft before posting it
gh api --paginate repos/<owner>/<repo>/issues/<number>/comments > comments.json
python3 scripts/check_shadow_review.py --comments-file comments.json
GITHUB_TOKEN="$(gh auth token)" python3 scripts/check_shadow_review.py --github --repo <owner>/<repo> --pr <number>
```

The check reads the comments live. After posting the review, re-run the failed check (`gh run rerun <run-id>`) or edit the PR description; there is no `issue_comment` trigger because its check run would attach to the default branch instead of the PR.

Other repositories opt in through the reusable workflows; see the PR Evidence Bundle gate and PR shadow review gate sections in `adapters/template/AGENTS.md`.

Planned later, once the pilot shows what is used: `gates/` (shared configs and a changed-files check planner) and `ci/` (reusable, cheap-by-default workflows).

## Adopting the core in a repository

1. Copy `adapters/template/AGENTS.md` to the repository root and fill in the repo map, commands, gotchas and definition of done.
2. Pin the core version in the adapter (see `VERSION` and [CHANGELOG.md](CHANGELOG.md)) and set `allowed_commit_emails` in its Commit identity section.
3. Copy `adapters/template/.github/pull_request_template.md` to `.github/pull_request_template.md` in the repository.
4. Make sure the repository has one local verification command that runs its gates from a clean checkout, and fill the CI parity table in its `AGENTS.md` so every gate that runs only locally is declared.
5. Enforce the Evidence Bundle in CI with the reusable `evidence-bundle.yml` workflow (or run `scripts/check_evidence_bundle.py` locally).
6. Require the shadow review comment in CI with the reusable `shadow-review.yml` workflow (or run `scripts/check_shadow_review.py` locally).
7. Opt in to intake: create the `factory` label, copy `adapters/template/.github/ISSUE_TEMPLATE/factory.yml` to `.github/ISSUE_TEMPLATE/factory.yml`, and ask the owner to register the repository (see the [intake contract](intake.md)).
8. Optionally, create the project's design principles and goals from [skills/design-principles.md](skills/design-principles.md) and [skills/project-goals.md](skills/project-goals.md), as described under Project decisions in the adapter template.
9. If the repository uses provider-specific files, keep them as thin shims that point to `AGENTS.md`.

## Principles

P1 Plain files · P2 Gates over guidance · P3 Evidence-based review · P4 One station at a time · P5 Generic core and work boundary · P6 Learn from every slip. See `AGENTS.md`.

## Work boundary

The core stays generic. Company code, names, paths, tickets, secrets and private investigation notes never enter it; anything that cannot leave a company stays in that company's own repositories.

## Status

v0.7.0. Shadow mode: a human reviews and signs off every PR.
