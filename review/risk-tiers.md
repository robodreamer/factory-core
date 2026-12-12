# Risk Tiers & Approval Policy

Rule of thumb: **round up when unsure.** If a change sits between two tiers, or you are unsure which tier fits, choose the higher tier. A PR takes the highest tier of any file it touches.

| Tier | Typical changes | Approval (shadow mode) | Target steady state (personal repos) |
| --- | --- | --- | --- |
| **low** | Docs, tests, formatting, small refactors with passing gates | Human + reviewer agent (shadow) | Reviewer agent, once shadow-mode agreement meets the target |
| **medium** | New examples, internal behavior changes covered by tests | Human + reviewer agent (shadow) | Reviewer agent up to the ceiling set per repo |
| **high** | Solver behavior, numerical changes, public API changes | Human, after a deeper verification pass | Human |
| **always-human** | Release/publish scripts, credentials or secrets, CI/deploy configuration, anything touching safety limits | Human only | Human only |

## Always-human triggers

A PR is **always-human** if it touches any of:

- release or publish scripts and release metadata;
- credentials, secrets, tokens or authentication;
- CI workflows, deploy configuration or runner settings;
- safety limits (velocity, torque, force, workspace or similar bounds).

## Shadow mode policy

During the pilot, the reviewer agent **never merges** and **never replaces human sign-off**. A human reviews every PR alongside the reviewer agent's shadow review, and every disagreement is logged in `log/mistakes.md`. The reviewer agent does not get AI-only approval rights until shadow-mode agreement meets a threshold fixed in advance.

## Work repositories

Work repositories start stricter: human approval is the default for every tier unless company policy says otherwise. Work adapters follow company policy and live inside the company's own repositories.
