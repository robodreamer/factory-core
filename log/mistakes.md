# Mistake Log

Log each caught slip once (about 30 seconds). Keep every entry **generic and sanitized**: no company names, company code, private paths, credentials or internal names.

Rule of thumb: **a second occurrence of the same pattern triggers a deterministic gate** (lint rule, test, import ban or CI check).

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
2. **Second occurrence triggers a gate.** Pick the strongest fix on the correction-to-gate ladder in `AGENTS.md`.
3. **Weekly pass.** Count entries by kind, pattern and repo. Pick the top pattern and write a bounded brief an agent can act on: **evidence**, **likely cause**, **bounded change**, and the **test** that keeps it fixed.
4. **Look at the owner, not only the agents.** Patterns like `skipped-gate` or `unverified-assumption` can point to human habits too.
5. **Keep it generic.** Work-specific entries are stripped of company details, or kept in the work adapter.

## Entries

<!-- Add new entries at the top of this list. -->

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
