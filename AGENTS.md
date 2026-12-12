# Factory Core: Canonical Agent Rules (v0.2.0)

These are the canonical rules for every repository that adopts `factory-core`, whichever model provider runs the agent. Read this file first, then read the repository's local `AGENTS.md` (its adapter) for the repo map, commands, local guardrails and definition of done.

Provider-specific files (for example a provider's own rules file or agent folder) are thin shims: they point here and to the local adapter, and never hold canonical rules of their own.

## Principles

- **P1: Plain files.** Rules live in plain Markdown files, shell scripts and CI checks that any agent can read. Provider-specific files only point to them.
- **P2: Gates over guidance.** A correction is done when it is a check (lint rule, type check, import ban, test or CI rule), not another line of advice. Never add escape hatches (`noqa`, `type: ignore`, skipped tests) without an explicit reason in the PR Evidence Bundle.
- **P3: Evidence-based review.** Review proof, not just diffs. Every PR arrives with an Evidence Bundle (`review/evidence-bundle.md`): test results, sim runs, plots or screenshots. Collaborators' PRs use the same template, gates and risk tiering.
- **P4: One station at a time.** Hand over one pipeline step at a time (plan, implement, pass gates, review, approve), and judge each handover by an exit measure chosen before looking at results.
- **P5: Generic core and work boundary.** Company-specific content never enters the core, the mistake log or examples. Work adapters live inside the company's own repositories and follow company policy.
- **P6: Learn from every slip.** Log each caught mistake once in `log/mistakes.md`, then turn it into a gate, a doc line or a cleanup.

## Workflow

1. **Plan before editing.** For any non-trivial change, write a short plan (intent, files, gates and evidence, risk tier) before modifying code. See `prompts/plan.md`.
2. **Work on a branch.** Implement the smallest clean change that satisfies the plan. See `prompts/implement.md`.
3. **Leave the loop green.** Run the repository's local verification command (for example `pixi run verify-agent`, `pytest`, lint, docs) and fix failures until local gates and CI are green. See `prompts/fix-to-green.md`.
4. **Bring evidence.** Fill out every section of the PR Evidence Bundle honestly, including `Not verified`.
5. **Shadow review.** A separate reviewer pass reads the plan, diff and evidence against `review/checklist.md` and `review/risk-tiers.md`. See `prompts/review.md`.
6. **Human sign-off.** During shadow mode, agents never merge. The repository owner reviews every PR and decides.

## Correction-to-gate ladder

When a mistake is corrected, pick the strongest form that fits, in this order:

1. **Architecture or API design**: remove the problem so it cannot happen.
2. **Lint rule or import ban**: ban it, with a message that says how to fix the root cause.
3. **Regression test**: pin it with a test that fails if it returns.
4. **Review checklist**: add it to `review/checklist.md` if only judgment can catch it.
5. **AGENTS.md prose**: write it as a rule here or in the local adapter, as the last resort.

## Cheap-by-default CI

- Default PR gates stay fast and cheap: lint, format, types, unit tests and docs builds.
- Expensive validation (long simulations, hardware-in-the-loop, large benchmarks, matrix builds) runs manually or on a schedule, not on every push.
- Do not add new CI jobs, matrix dimensions or paid runners without saying why in the Evidence Bundle.
- Gate commands should run from a clean checkout with one command, so any agent can run them.

## Private-context hygiene

Never commit into the core or any shared or public repository:

- local machine paths or user-specific configuration;
- private integration details, credentials, tokens or secrets;
- branch-cleanup logs or other operational scratch notes;
- customer- or company-specific investigation notes, names, tickets or code.

If a lesson comes from private work, write down only the generic pattern.

## Risk

Classify every PR with `review/risk-tiers.md`. **Round up when unsure.** Any change that touches an always-human path needs human approval.
