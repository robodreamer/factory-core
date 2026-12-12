# Factory Core — Canonical Agent Rules (v0.1.0)

These rules apply to every repository that adapts `factory-core`, regardless of model provider (Codex, Claude, Grok Build, or others). Read this file first, then read the repository's local `AGENTS.md` for repo-specific maps, commands, and guardrails.

## Core principles

1. **Plan before editing.** For any non-trivial change, write a short plan (goal, files to touch, verification plan, risk tier) before modifying code.
2. **Gates over prose.** Every recurring mistake should become a deterministic check (lint, type check, import ban, test, or CI rule) rather than another line of advice. Never add escape hatches (`noqa`, `type: ignore`, skipped tests) without an explicit reason in the PR Evidence Bundle.
3. **Leave the loop green.** Run the repository's local verification command (e.g., `pixi run verify-agent`, `pytest`, lint, docs) and fix failures until everything is green before opening or finalizing a PR.
4. **Bring evidence, not just diffs.** Every PR must fill out the Evidence Bundle template (Intent, What changed, Gates run, Evidence, Risk tier, Not verified).
5. **Round up risk when unsure.** Classify every PR using `review/risk-tiers.md`. If a change sits on the boundary between two tiers, choose the higher tier.
6. **Keep public and shared files clean.** Never commit local machine paths, credentials, private investigation notes, or company-specific details into generic or public repositories.
