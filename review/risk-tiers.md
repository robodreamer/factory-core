# Risk Tiers & Approval Policy

Rule of thumb: **round up when unsure.**

| Tier | Typical changes | Approval (shadow mode / pilot) | Target steady-state (personal repos) |
| --- | --- | --- | --- |
| **Low** | Docs, tests, formatting, small refactors with passing gates | Human + reviewer agent (shadow) | Reviewer agent after shadow agreement meets target |
| **Medium** | New examples, internal behavior changes covered by tests | Human + reviewer agent (shadow) | Reviewer agent up to repo ceiling |
| **High** | Solver behavior, numerical changes, public API changes | Human (deeper verification pass) | Human |
| **Always human** | Release/publish scripts, credentials, CI/deploy config, safety limits | Human only | Human only |

## Shadow mode rule
During the pilot, the reviewer agent **never merges** and **never replaces human sign-off**. Every PR gets a human review alongside the reviewer agent's shadow review, and disagreements are recorded in `log/mistakes.md`.
