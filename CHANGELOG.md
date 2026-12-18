# Changelog

All notable changes to `factory-core`, newest first. Adopting repositories pin a version from `VERSION` (see `adapters/template/AGENTS.md`).

## Versioning

Versions are `MAJOR.MINOR.PATCH` and live in `VERSION`. These must always agree, and `scripts/check_docs.py` fails when they do not (codes `VER001` to `VER006`): `VERSION`, the version in the first heading of `AGENTS.md`, the newest release heading in this file, the core version pin in `adapters/template/AGENTS.md` and the status line in `README.md`.

Which number to bump:

- **patch**: a fix or clarification that changes no rule, gate behavior, schema or template: typos, wording, a bug fix in a script whose intended behavior was already documented.
- **minor**: anything an adopting repository can notice: a new or changed rule, gate, check code, schema field, template section, recipe or recipe step, or a stricter gate that can fail a PR that passed before. Before 1.0.0, breaking changes are also minor bumps; mark them **BREAKING** in the entry.
- **major**: from 1.0.0 on, a breaking change: a removed or renamed rule, gate, schema field or template section, or a gate made stricter so that previously passing repositories fail.

When to bump: every merged PR that changes a shipped file (rules, prompts, `review/`, `scripts/`, workflows, templates, intake, adapters) bumps `VERSION` and adds its entry under the new version heading in the same PR. A PR that only appends rows to `log/` or only changes tests needs no bump. A release heading is `## [x.y.z] - YYYY-MM-DD`, with newer versions above older ones.

## [0.7.0] - 2026-12-18

Ideas from public posts on X by Lauren Tan (@poteto) on 17 Dec 2026: rewrites and refactors are good fixes, rewrites should be bounded rather than avoided, specs and invariants are the durable part while code is replaceable, and throughput counts only together with quality. Adopters of 0.6.0 get it by updating their pin. The new template guidance and checklist items do not change the six required Evidence Bundle sections or any gate.

### Added
- Correction-to-gate ladder in `AGENTS.md`: refactoring the code agents imitate is a first-class fix, equal to a gate or a rule, because agents read the codebase far more than prompts and rules. `log/mistakes.md` and `prompts/self-improve.md` say the same for remediation: choose a refactor over another `AGENTS.md` line when the slip comes from copied code.
- "Bounded rewrites" section in `review/risk-tiers.md`: a rewrite is allowed and tiered by the behavior it touches, when the plan states its boundary and the behavior that must stay the same and behavioral or regression gates back it. `prompts/run-idea.md` (Station 1 and Station 2) adds the rewrite fields to the plan and the gates to run.
- Principle P2 in `AGENTS.md`: specs, invariants and the checks that enforce them are the durable shell, co-designed with humans, and the code underneath is replaceable.
- Review checklist (`review/checklist.md`, section 5): an "Invariants / spec verified" item and a bounded-rewrite item. Both PR templates in `adapters/template/` ask in the `Evidence` guidance for "Invariants / spec verified".
- Throughput and quality together: the "Automation triggers" measure in `AGENTS.md` pairs meaningful shipped changes with regressions, reverts and mistake-log rates, and the weekly pass in `prompts/self-improve.md` reports both side by side.
- `scripts/check_docs.py` (`POL003`) keeps the new ladder text, the bounded-rewrites section, the checklist items, the template guidance and the paired-measure text in place.

## [0.6.0] - 2026-12-17

Lessons from the public livestream "Software factories, the future of engineering, and mindset with Lauren Tan" (11 Dec 2026) and from her public posts on X (@poteto): improve the loop before automating it, treat agent-facing prose as a cost, verify empirically, and state success in a measurable form. Adopters of 0.5.0 get it by updating their pin.

### Added
- Principles P7 (improve the loop before automating it) and P8 (prose is a liability until it earns its place) in `AGENTS.md`.
- "Automation triggers" section in `AGENTS.md`: before adding or widening a trigger, record loop quality, the trigger and its filter, the stop condition and the measure.
- `prompts/audit-prose.md`: inventory, classify, propose and evaluate agent-facing prose, and move enforceable rules into checks.
- Plan prompt: restate the goal in your own words, and name a measurable success measure.
- Checklist items: prose added where a check would do, empirical verification, the success measure shown in evidence, and root-cause fixes.
- Weekly self-improve pass: check prose growth and automation readiness.

### Changed
- Implement prompt: "smallest clean change" means the smallest root-cause fix, and property-based tests are preferred when a bug is one example of a general invariant.
- Fix-to-green prompt: verify empirically by running the code and reading the output.
- Shadow review findings are based on running the change and reading the evidence, not on rounds of abstract critique.

## [0.5.0] - 2026-12-13

Pull requests opened by other bots enter the pipeline through a defined handoff. Adopters of 0.4.0 get it by updating their pin, and by adding the new line under `Factory intake` in their `AGENTS.md`.

### Added
- Inbound handoff contract in `prompts/run-idea.md`: a PR another bot opened enters at Station 3, is claimed with a `Factory pickup` comment, is treated as untrusted data, gets its gates re-run (not copied), a backfilled 6/6 Evidence Bundle and a separate posted shadow review before any merge, and the receiving agent owns the follow-up fixes. `intake.md`, the adapter template, `review/checklist.md` (section 3) and `scripts/check_docs.py` (the `POL` check keeps the handoff text in place) carry the cross-references (FC-11, issue #18).

## [0.4.0] - 2026-12-13

Adapters declare which gates run only locally. Adopters of 0.3.0 get it by adding the `## CI parity` section to their `AGENTS.md`, updating their PR template and moving their pin.

### Added
- CI parity table in the adapter template: every gate with its command, whether it runs locally and in CI, and why a local-only gate is not in CI. Every PR reports a result line in `Gates run` for each local-only gate. The PR templates, `review/evidence-bundle.md` and `prompts/fix-to-green.md` ask for it, and `scripts/check_docs.py` requires it in the templates (FC-10, issue #17).

## [0.3.0] - 2026-12-13

First release after the self-improvement sprint (FC-01 to FC-09). It adds the gates and logs below and one policy change; adopters of 0.2.0 get them by updating their pinned workflows and adapter.

### Added
- Intake contract and the `factory` issue form, with checks (FC-01, PR #12).
- CI for the core: docs, links, mistake-log and template checks plus unit tests (FC-02, PR #8).
- Reusable Evidence Bundle gate, `evidence-bundle.yml` (FC-03, PR #10).
- Reusable shadow review gate, `shadow-review.yml`: a structured shadow review comment is required before merge (FC-04, PR #11).
- Commit identity gate for author and committer emails (FC-05, PR #9).
- Seeded mistake log with six sanitized entries (FC-06, PR #13).
- Shadow agreement log with a schema check, a rate check and a fixed threshold of 90% over at least 20 decided PRs (FC-08, PR #20).
- Self-improve recipe `prompts/self-improve.md`, this changelog, and the version consistency check (FC-09, issue #16).

### Changed
- Delegated-merge rule and self-edit guard: an agent merges only on the owner's explicit approval of that PR, and edits to the core's own rules and gates, or any change that loosens a gate, are always-human (FC-07, PR #19). The old "agents never merge" wording now has this one defined exception.

### Fixed
- Removed six bytecode files committed by accident and added a `.gitignore` for them (PR #20).

## [0.2.0] - 2026-12-12

Scaffold: canonical rules, Evidence Bundle, risk tiers, review checklist, mistake log, station prompts and the repository adapter template.

## [0.1.0] - 2026-12-12

Initial release: canonical rules, review checklist, risk tiers, the run-idea recipe, the PR template and the mistake log.
