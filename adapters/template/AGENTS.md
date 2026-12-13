# AGENTS.md (repo adapter template)

Copy this file to the root of a repository and fill in the placeholders. Keep it thin: shared rules live in `factory-core`; this file holds only what is local to this repository.

## Core

- Read the `factory-core` canonical rules first: `AGENTS.md`, `review/checklist.md`, `review/risk-tiers.md`, `review/evidence-bundle.md`.
- **Core version pin:** `factory-core` v0.2.0 (synced from commit `<sha>`). Update the pin deliberately, in its own PR.
- **Core location:** `<path or reference where this repo reads the core>`.

Provider-specific files in this repo (if any) are thin shims that point to this file and to the core.

## Commit identity

Every commit in this repository must use an approved identity, for both the author and the committer. Rebase and API merges can stamp a different committer than the author, so the gate checks both.

```text
allowed_commit_emails: <owner-personal-email>
```

- Replace the placeholder with a comma-separated list of the emails this repository allows, for example `dev@example.com, dev-alt@example.com`. Matching is case-insensitive.
- The `factory-core` gate `scripts/check_commit_identity.sh` reads this field with `--config AGENTS.md`, or takes `--allowed <csv>` or the `ALLOWED_COMMIT_EMAILS` environment variable (for example a CI repository variable).
- An empty list, a missing field or a leftover placeholder fails the gate on purpose; it never passes silently.
- Run it on a PR range: `scripts/check_commit_identity.sh --config AGENTS.md --range origin/main..HEAD`.

## Repo map

| Path | Purpose |
| --- | --- |
| `<src/>` | `<core library or package>` |
| `<tests/>` | `<tests>` |
| `<examples/>` | `<examples>` |
| `<docs/>` | `<documentation>` |

## Quick commands

```bash
<install command>
<build command>
<local verification command, e.g. pixi run verify-agent>
<test command>
<lint / format command>
<docs command>
```

## Local gotchas

- `<repo-specific pitfall, convention or environment note>`
- `<domain terms: link to a local context file if one exists>`

## Local rules

- `<domain guardrails that apply only to this repo>`

## Definition of done

- [ ] The change matches the approved plan, with no scope creep.
- [ ] Tests added or updated; bug fixes include a regression test.
- [ ] Local verification command passes and CI is green on the latest commit.
- [ ] PR uses the Evidence Bundle template and fills every section.
- [ ] Risk tier assigned per the core's `review/risk-tiers.md`, rounded up when unsure.
- [ ] Commit author and committer emails are on this repository's `allowed_commit_emails` list.
- [ ] No local paths, credentials, private integration details or company-specific notes committed.
