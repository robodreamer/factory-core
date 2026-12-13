# Risk Tiers & Approval Policy

Rule of thumb: **round up when unsure.** If a change sits between two tiers, or you are unsure which tier fits, choose the higher tier. A PR takes the highest tier of any file it touches.

| Tier | Typical changes | Approval (shadow mode) | Target steady state (personal repos) |
| --- | --- | --- | --- |
| **low** | Docs, tests, formatting, small refactors with passing gates | Human + reviewer agent (shadow) | Reviewer agent, once shadow-mode agreement meets the target |
| **medium** | New examples, internal behavior changes covered by tests | Human + reviewer agent (shadow) | Reviewer agent up to the ceiling set per repo |
| **high** | Solver behavior, numerical changes, public API changes | Human, after a deeper verification pass | Human |
| **always-human** | Release/publish scripts, credentials or secrets, CI/deploy configuration, anything touching safety limits, factory-core's own rules and gates, any change that loosens a gate | Human only | Human only |

## Always-human triggers

A PR is **always-human** if it touches any of:

- release or publish scripts and release metadata;
- credentials, secrets, tokens or authentication;
- CI workflows, deploy configuration or runner settings;
- safety limits (velocity, torque, force, workspace or similar bounds);
- factory-core's own rules and gates: in `factory-core`, any edit to `AGENTS.md`, `intake.md`, `review/`, `scripts/check_*` or `.github/` (workflows and issue forms), because these files decide what every other PR must pass;
- any change, in any repository, that loosens a gate: removing, skipping or weakening a check, widening an allowlist, lowering a threshold, making a required check optional, or adding a bypass or escape hatch.

A reviewer who cannot tell whether a change tightens or loosens a gate treats it as loosening (round up).

## Shadow mode policy

During the pilot, the reviewer agent **never merges** and **never replaces human sign-off**. A human reviews every PR alongside the reviewer agent's shadow review, and every disagreement is logged in `log/mistakes.md`. The reviewer agent does not get AI-only approval rights until shadow-mode agreement meets a threshold fixed in advance.

An agent may still merge as a **delegated merge** when the owner explicitly approves that specific PR, under the conditions in the "Delegated merge" section of `AGENTS.md`. The owner's recorded approval is the sign-off; the shadow review alone never is.

## Work repositories

Work repositories start stricter: human approval is the default for every tier unless company policy says otherwise. Work adapters follow company policy and live inside the company's own repositories.
