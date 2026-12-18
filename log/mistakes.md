# Mistake Log

Log each caught slip once (about 30 seconds). Keep every entry **generic and sanitized**: no company names, company code, private paths, credentials or internal names.

Rule of thumb: **a second occurrence of the same pattern triggers a deterministic gate** (lint rule, test, import ban or CI check).

**Refactoring is a first-class fix.** When the slip comes from agents imitating confusing, duplicated or outdated code, refactoring or rewriting that code counts as a full fix, equal to a gate or a rule. Agents read the codebase far more than prompts and rules, so cleaning up the code they copy prevents the repeat better than adding `AGENTS.md` lines. Record it with `kind: cleanup`, describe the refactor in `fix`, and add a regression test where one fits.

## Entry schema

```yaml
- date: YYYY-MM-DD
  repo: <generic repo name>
  slipped: <one plain sentence describing what went wrong>
  caught_by: human | gate | reviewer-agent | collaborator
  kind: cleanup | documentation | guardrail
  pattern: copied-workaround | skipped-gate | unverified-assumption | scope-creep | setup-or-access
  fix: <gate, doc line or cleanup, with a link>
  recurred: no | yes
```

### Fields

| Field | Meaning |
| --- | --- |
| `date`, `repo` | When and where it happened |
| `slipped` | One plain sentence describing the slop |
| `caught_by` | The human owner, a gate, the reviewer agent, or a collaborator |
| `kind` | `cleanup` (remove or reuse), `documentation` (write a convention where agents look first), or `guardrail` (a check that keeps it fixed) |
| `pattern` | Starter set: copied workaround, skipped gate, unverified assumption, scope creep, setup or access problem |
| `fix` | The gate, doc line or cleanup that follows, with a link |
| `recurred` | Whether the same slip returned after the fix |

## Workflow

1. **Log immediately** when a slip is caught. A slip that is not logged will repeat.
2. **Second occurrence triggers a gate.** Pick the strongest fix on the correction-to-gate ladder in `AGENTS.md`, and consider refactoring the code agents imitate before adding prose.
3. **Weekly pass.** Count entries by kind, pattern and repo. Run the recipe in [prompts/self-improve.md](../prompts/self-improve.md). Pick the top pattern and write a bounded brief an agent can act on: **evidence**, **likely cause**, **bounded change**, and the **test** that keeps it fixed.
4. **Look at the owner, not only the agents.** Patterns like `skipped-gate` or `unverified-assumption` can point to human habits too.
5. **Keep it generic.** Work-specific entries are stripped of company details, or kept in the work adapter.

## Entries

<!-- Add new entries at the top of this list. -->

Seeded for FC-06 (issue #7): real lessons from the first pipeline runs, sanitized to the generic pattern. Each entry names the deterministic gate that now enforces it on `main`, or says that the gate is still proposed.

### Work-email identity stamped on commits

```yaml
- date: 2026-12-12
  repo: factory-core
  slipped: Early commits on a personal repository were authored or committed with a work email, and a web or API commit stamped a committer (the hosting service or a work identity) different from the author.
  caught_by: human
  kind: guardrail
  pattern: setup-or-access
  fix: Commit identity gate checks author AND committer emails of every commit against a per-repo allowlist (FC-05); see [scripts/check_commit_identity.sh](../scripts/check_commit_identity.sh), the `allowed_commit_emails` field in [the adapter template](../adapters/template/AGENTS.md) and the identity step in [ci.yml](../.github/workflows/ci.yml). History was rewritten with the personal identity.
  recurred: no
```

### Shadow review left in chat instead of on the PR

```yaml
- date: 2026-12-13
  repo: pilot-repo
  slipped: Shadow reviews of pipeline PRs were delivered in chat or summarized inside the PR description, so the PR itself carried no review comment that a gate or a later reader could check.
  caught_by: human
  kind: guardrail
  pattern: skipped-gate
  fix: Structured shadow review comment format in [review/checklist.md](../review/checklist.md) (section 7), required prompts, and a gate that fails a PR without an approving structured shadow review comment from a trusted author (FC-04); see [scripts/check_shadow_review.py](../scripts/check_shadow_review.py) and [shadow-review.yml](../.github/workflows/shadow-review.yml).
  recurred: no
```

### Evidence Bundle missing on a cross-agent PR handoff

```yaml
- date: 2026-12-13
  repo: pilot-repo
  slipped: A PR opened by a different agent in a handoff used its own headings instead of the six Evidence Bundle sections, so the reviewer had no standard evidence to check.
  caught_by: reviewer-agent
  kind: guardrail
  pattern: skipped-gate
  fix: Reusable Evidence Bundle gate fails a PR whose description lacks any of the six sections or leaves one empty or as a placeholder (FC-03); see [scripts/check_evidence_bundle.py](../scripts/check_evidence_bundle.py), [evidence-bundle.yml](../.github/workflows/evidence-bundle.yml) and [review/evidence-bundle.md](../review/evidence-bundle.md).
  recurred: no
```

### No CI on the core repository

```yaml
- date: 2026-12-12
  repo: factory-core
  slipped: The core repository shipped its first scaffold with no CI workflow, so changes to rules, prompts, templates and the mistake log were checked only by hand.
  caught_by: human
  kind: guardrail
  pattern: skipped-gate
  fix: CI workflow [ci.yml](../.github/workflows/ci.yml) runs the docs and schema checker and the unit tests on every PR and on pushes to `main` (FC-02); see [scripts/check_docs.py](../scripts/check_docs.py).
  recurred: no
```

### Local-only gates not enforced by CI

```yaml
- date: 2026-12-13
  repo: pilot-repo
  slipped: Pipeline PRs reported local-only checks (lint and format on touched files, local link and privacy greps) in their Evidence Bundles, while CI ran a different set of commands, so a green CI run did not prove the local gates and a skipped local gate would go unnoticed.
  caught_by: reviewer-agent
  kind: guardrail
  pattern: unverified-assumption
  fix: Proposed, not yet implemented. A parity check that lists the commands of the repository's local verification command and of its PR CI workflow and fails when a required gate runs in only one of them; until then, the Evidence Bundle `Gates run` section should name which gates ran locally and which ran in CI.
  recurred: no
```

### Mistakes log left unseeded

```yaml
- date: 2026-12-13
  repo: factory-core
  slipped: The mistakes log kept only its schema and an illustrative example through the first pipeline runs, so the lessons above were not written down where the next agent would read them.
  caught_by: human
  kind: documentation
  pattern: skipped-gate
  fix: Mistake-log schema check (`LOG001` to `LOG007`) in [scripts/check_docs.py](../scripts/check_docs.py) keeps every entry well formed (FC-02), and this change seeds the real entries (FC-06); new `factory` tasks are filed through the intake contract in [intake.md](../intake.md) (FC-01).
  recurred: no
```

### Illustrative example (not a real entry)

```yaml
- date: 2026-12-06
  repo: <repo>
  slipped: Agent added a second helper that duplicates an existing one.
  caught_by: reviewer-agent
  kind: cleanup
  pattern: copied-workaround
  fix: Reuse check added to gates; duplicate removed (PR link).
  recurred: no
```
