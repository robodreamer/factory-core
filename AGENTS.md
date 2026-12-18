# Factory Core: Canonical Agent Rules (v0.7.0)

These are the canonical rules for every repository that adopts `factory-core`, whichever model provider runs the agent. Read this file first, then read the repository's local `AGENTS.md` (its adapter) for the repo map, commands, local guardrails and definition of done.

Provider-specific files (for example a provider's own rules file or agent folder) are thin shims: they point here and to the local adapter, and never hold canonical rules of their own.

## Principles

- **P1: Plain files.** Rules live in plain Markdown files, shell scripts and CI checks that any agent can read. Provider-specific files only point to them.
- **P2: Gates over guidance.** A correction is done when it is a check (lint rule, type check, import ban, test or CI rule), not another line of advice. Never add escape hatches (`noqa`, `type: ignore`, skipped tests) without an explicit reason in the PR Evidence Bundle. Specs, invariants and the checks that enforce them are the durable shell of a repository, co-designed with humans; the code underneath is replaceable, including by a bounded rewrite (see `review/risk-tiers.md`). A change may replace the code freely, but it keeps the shell intact or changes it deliberately, with the owner's approval.
- **P3: Evidence-based review.** Review proof, not just diffs. Every PR arrives with an Evidence Bundle (`review/evidence-bundle.md`): test results, sim runs, plots or screenshots. Collaborators' PRs use the same template, gates and risk tiering.
- **P4: One station at a time.** Hand over one pipeline step at a time (plan, implement, pass gates, review, approve), and judge each handover by an exit measure chosen before looking at results.
- **P5: Generic core and work boundary.** Company-specific content never enters the core, the mistake log or examples. Work adapters live inside the company's own repositories and follow company policy.
- **P6: Learn from every slip.** Log each caught mistake once in `log/mistakes.md`, then turn it into a gate, a doc line or a cleanup.
- **P7: Improve the loop before automating it.** A "factory" is an automated trigger (a schedule, an event, a watcher) that starts a loop in which an agent writes and verifies a change. Add or widen a trigger only when that loop is already high trust: agents write good changes and verify them with gates and evidence, without a human finding the problems. Automating a low-trust loop only produces more slop for someone to review.
- **P8: Prose is a liability until it earns its place.** Every rule, skill, prompt and doc line is read or injected again and again, so it costs tokens and can go stale. Prefer a check, a type, a script or a generator. Keep prose only for judgment that no check can make, keep it short, and review the core's own prose on a schedule (`prompts/audit-prose.md`).

## Workflow

1. **Plan before editing.** For any non-trivial change, write a short plan (intent, files, gates and evidence, risk tier) before modifying code. See `prompts/plan.md`.
2. **Work on a branch.** Implement the smallest clean change that satisfies the plan. See `prompts/implement.md`.
3. **Leave the loop green.** Run the repository's local verification command (for example `pixi run verify-agent`, `pytest`, lint, docs) and fix failures until local gates and CI are green. See `prompts/fix-to-green.md`.
4. **Bring evidence.** Fill out every section of the PR Evidence Bundle honestly, including `Not verified`.
5. **Shadow review.** A separate reviewer pass reads the plan, diff and evidence against `review/checklist.md` and `review/risk-tiers.md`. See `prompts/review.md`.
6. **Human sign-off.** During shadow mode, the repository owner reviews every PR and decides. Agents never merge on their own; an agent merges only as a delegated merge (see "Delegated merge").

## Delegated merge

During shadow mode an agent may merge a pull request only when the owner has asked it to merge that specific PR. A delegated merge carries out the owner's decision; it is not an agent's approval, so it is allowed for every risk tier, including `always-human`. Right before merging, the agent checks that all of these hold:

1. **Explicit approval:** the owner approved merging this PR, by number, after its latest commit. The approval is recorded on the PR: the owner's own comment or review, or a comment by the agent that quotes the approval and says where and when it was given. A general go-ahead, a task description, a note in memory or an approval for another PR is not approval.
2. **Same head:** the head commit has not changed since the approval. A new push needs a new approval.
3. **Green CI:** every check on the head commit passed, including the commit identity gate.
4. **Evidence Bundle:** the PR description carries all six sections, filled out (the `evidence-bundle` check passes).
5. **Shadow review:** the newest shadow review comment on the PR approves (the `shadow-review` check passes).

The agent then merges with the repository's merge method in a way that keeps the approved author and committer identity (for example, a fast-forward push from a clone configured with the allowlisted identity, not a web or API merge that stamps another committer), and deletes the branch. If any condition fails, the agent stops and reports what is missing instead of merging.

## Correction-to-gate ladder

When a mistake is corrected, pick the strongest form that fits, in this order:

1. **Architecture or API design**: remove the problem so it cannot happen.
2. **Lint rule or import ban**: ban it, with a message that says how to fix the root cause.
3. **Regression test**: pin it with a test that fails if it returns.
4. **Review checklist**: add it to `review/checklist.md` if only judgment can catch it.
5. **AGENTS.md prose**: write it as a rule here or in the local adapter, as the last resort.

Also look one step up: if the same kind of mistake keeps coming back through different doors, the fix may be the shape of the code (an API that cannot express the mistake, a clearer module boundary, deleting the dead code or legacy API that agents copy) rather than one more check.

**Refactor the code agents imitate.** Agents read the codebase far more than the rules, so confusing or duplicated code teaches the same mistake again, and another `AGENTS.md` line rarely stops that. A refactor that makes the confusing code clear, or removes the example agents copy, is a first-class fix, equal to a gate or a rule. Choose it when the mistake comes from imitating existing code, and still pin the behavior with a regression test where one fits.

## Cheap-by-default CI

- Default PR gates stay fast and cheap: lint, format, types, unit tests and docs builds.
- Expensive validation (long simulations, hardware-in-the-loop, large benchmarks, matrix builds) runs manually or on a schedule, not on every push.
- Do not add new CI jobs, matrix dimensions or paid runners without saying why in the Evidence Bundle.
- Gate commands should run from a clean checkout with one command, so any agent can run them.

## Automation triggers

Before adding a new automated trigger, or letting an existing one start more work on its own, record on the PR or issue:

1. **Loop quality:** which gates and evidence already let the loop catch bad changes without a human. If the answer is "a human reviews everything", improve the loop first (P7).
2. **Trigger and filter:** what starts the loop, and how often it can fire. Filter events so the trigger cannot start runs on noise.
3. **Stop condition:** who reviews the result and what stops a bad run from merging. Shadow mode and the delegated-merge rules still apply to every PR a trigger starts.
4. **Measure:** how the owner will tell whether the automation helped, decided before it runs. Pair a throughput measure (meaningful shipped changes, such as user-facing improvements or releases, not the raw PR count) with a quality measure (regressions, reverts, repeated entries in the mistake log, human fix-ups). The automation step is a success only when throughput holds or rises and the quality measures do not get worse.

## Private-context hygiene

Never commit into the core or any shared or public repository:

- local machine paths or user-specific configuration;
- private integration details, credentials, tokens or secrets;
- branch-cleanup logs or other operational scratch notes;
- customer- or company-specific investigation notes, names, tickets or code.

If a lesson comes from private work, write down only the generic pattern.

## Risk

Classify every PR with `review/risk-tiers.md`. **Round up when unsure.** Any change that touches an always-human path needs human approval.
