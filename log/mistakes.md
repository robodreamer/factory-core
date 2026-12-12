# Mistake Log

Log each caught slip once (30 seconds). Keep every entry **generic and sanitized**—no company code, private paths, credentials, or internal names.

Rule of thumb: **a second occurrence of the same pattern triggers a deterministic gate** (lint rule, test, import ban, or CI check).

## Entry format

```yaml
- date: YYYY-MM-DD
  repo: <repo-name>
  slipped: <one plain sentence describing what went wrong>
  caught_by: human | gate | reviewer-agent | collaborator
  kind: cleanup | documentation | guardrail
  pattern: copied-workaround | skipped-gate | unverified-assumption | scope-creep | setup-blocker
  fix: <gate, doc line, or cleanup PR link>
  recurred: no | yes
```

## Entries

<!-- Add new entries at the top of this list. -->
