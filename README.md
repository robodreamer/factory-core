# factory-core

Model-agnostic personal software factory rules, review checklists, risk tiers, prompts, and mistake log.

`factory-core` is a shared core of plain Markdown files that any coding agent can read, whichever model provider runs it. Each repository adopts it through a thin adapter that points at a pinned core version and adds only local rules, commands and gotchas. Every change goes through the same gates, arrives with an Evidence Bundle, is reviewed by risk tier, and every caught mistake feeds back into the core as a gate, a doc line or a cleanup.

## Directory map

```
factory-core/
  AGENTS.md                     # canonical rules every agent reads first
  VERSION                       # core version, pinned by adapters
  README.md
  review/
    checklist.md                # what a reviewer (agent or human) checks
    risk-tiers.md               # low / medium / high / always-human
    evidence-bundle.md          # what a PR must show before review
  prompts/
    plan.md                     # scope a crisp plan
    implement.md                # implement the approved plan on a branch
    fix-to-green.md             # loop until local gates and CI are green
    review.md                   # shadow review pass
    run-idea.md                 # end-to-end recipe across the stations
  log/
    mistakes.md                 # sanitized, generic mistake log
  scripts/
    check_docs.py               # docs, link, mistake-log and template checks (CI gate)
    check_commit_identity.sh    # author and committer email allowlist gate (CI gate)
  tests/
    test_check_docs.py          # unittest suite for the checker, incl. broken fixtures
    test_check_commit_identity.py  # unittest suite for the identity gate (temporary git repos)
  .github/
    workflows/
      ci.yml                    # runs the checker and tests on pull requests and main
  adapters/
    template/
      AGENTS.md                 # starter repo adapter with core version pin
      PULL_REQUEST_TEMPLATE.md  # v0.1 PR template (kept for reference)
      .github/
        pull_request_template.md  # ready-to-copy PR template with the Evidence Bundle
```

## Local checks

Run from a clean checkout; CI runs these commands:

```bash
python3 scripts/check_docs.py
python3 -m unittest discover -s tests -v
```

CI also runs the commit identity gate when the `ALLOWED_COMMIT_EMAILS` repository variable is set (otherwise it warns that the gate is not enforced). Run it locally against a PR range with an allowlist of your own:

```bash
scripts/check_commit_identity.sh --allowed dev@example.com --range origin/main..HEAD
scripts/check_commit_identity.sh --config AGENTS.md --range origin/main..HEAD
```

It checks both the author and the committer email of every commit, case-insensitively, and fails on a missing or empty allowlist.

Planned later, once the pilot shows what is used: `skills/`, `gates/` (shared configs and a changed-files check planner) and `ci/` (reusable, cheap-by-default workflows).

## Adopting the core in a repository

1. Copy `adapters/template/AGENTS.md` to the repository root and fill in the repo map, commands, gotchas and definition of done.
2. Pin the core version in the adapter (see `VERSION`) and set `allowed_commit_emails` in its Commit identity section.
3. Copy `adapters/template/.github/pull_request_template.md` to `.github/pull_request_template.md` in the repository.
4. Make sure the repository has one local verification command that runs its gates from a clean checkout.
5. If the repository uses provider-specific files, keep them as thin shims that point to `AGENTS.md`.

## Principles

P1 Plain files · P2 Gates over guidance · P3 Evidence-based review · P4 One station at a time · P5 Generic core and work boundary · P6 Learn from every slip. See `AGENTS.md`.

## Work boundary

The core stays generic. Company code, names, paths, tickets, secrets and private investigation notes never enter it; anything that cannot leave a company stays in that company's own repositories.

## Status

v0.2.0 scaffolding. Shadow mode: a human reviews and signs off every PR.
