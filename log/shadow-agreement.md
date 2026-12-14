# Shadow Agreement Log

Records the reviewer agent's shadow verdict next to the human owner's decision for every reviewed PR. It measures how often the shadow review and the human agree, so the question "can the reviewer agent get more approval rights?" is answered from data against a threshold fixed in advance, not from a feeling. Keep every row **generic and sanitized**: no company names, private paths, credentials or internal names.

## Threshold

Fixed before any rate was computed. Changing either number is a change to the pipeline's own rules: it needs its own PR with the owner's explicit approval, and it never happens in the same PR as rows that would pass or fail the new number.

- **Agreement threshold:** 90%
- **Minimum sample:** 20 decided PRs

The reviewer agent gets no extra approval rights until the agreement rate is at or above the threshold over at least the minimum sample, and then only by a separate, owner-approved change to `review/risk-tiers.md`. Until then, shadow mode stays as described there. A rate below the threshold, or a sample below the minimum, changes nothing.

## Entry schema

```yaml
- date: YYYY-MM-DD
  repo: <generic repo name>
  pr: <pull request number>
  shadow_verdict: approve | changes-requested
  shadow_risk_tier: low | medium | high | always-human
  human_decision: approved-merged | changes-requested | rejected
  human_risk_tier: low | medium | high | always-human | not-recorded
  agree: yes | no
  note: <one plain sentence, or none>
```

### Fields

| Field | Meaning |
| --- | --- |
| `date`, `repo`, `pr` | The day the human decided, the generic repository name and the PR number |
| `shadow_verdict` | The verdict of the **newest** shadow review comment on the PR before the human decided |
| `shadow_risk_tier` | The risk tier named in that shadow review |
| `human_decision` | What the owner decided: `approved-merged`, `changes-requested` or `rejected` |
| `human_risk_tier` | The tier the owner assigned, or `not-recorded` when the owner gave a decision but no tier |
| `agree` | `yes` when `approve` meets `approved-merged`, or `changes-requested` meets `changes-requested` or `rejected`; otherwise `no`. The check enforces this rule |
| `note` | Anything that explains the row, such as a disagreement or a follow-up review |

Agreement is about the verdict. Tier agreement is a separate measure: it is only meaningful for rows where `human_risk_tier` is recorded, and rows marked `not-recorded` are left out of it.

## Workflow

1. **Append one row per PR** once the human decides (merge, reject or request changes), at the end of the entries. Use the newest shadow review on the PR.
2. **A disagreement also gets a `log/mistakes.md` entry**, as `review/risk-tiers.md` requires, and names the check or checklist line that would have caught it.
3. **Update the current rate** below in the same change. `scripts/check_docs.py` recomputes it from the rows and fails when the line is stale.
4. **Compare the rate with the threshold** only through the rule in the Threshold section.

## Current rate

**Current rate:** 13 of 13 PRs agree (100%)

Backfilled in FC-08 (issue #15) from the pilot's merged PRs. Every one was approved and merged by the owner after an approving shadow review, so the sample is one-sided: it contains no disagreement and no shadow `changes-requested` verdict, so it says little about how the reviewer behaves when it should object. The owner stated no risk tier of their own on these PRs, hence `not-recorded`.

## Entries

<!-- Add new rows at the end of this list. -->

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 8
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Two shadow reviews (initial and follow-up), both approving; the newest one is counted. Merged by fast-forward as 586dbe6.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 9
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Merged by fast-forward as 2466a23.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 10
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Merged by fast-forward as 1c16fdf.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 11
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Merged by fast-forward as 8d6c7e7.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 12
  shadow_verdict: approve
  shadow_risk_tier: medium
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Merged by fast-forward as c8e692e.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 13
  shadow_verdict: approve
  shadow_risk_tier: low
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Merged by fast-forward as 5cc9d99.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 19
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: The owner's approval was recorded on the PR as a comment before the merge (delegated-merge rule); merged by fast-forward as d60743f.
```

```yaml
- date: 2026-12-13
  repo: pilot-repo-a
  pr: 15
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Adopted the core gates in a pilot repository. Merged by fast-forward as 0f09753.
```

```yaml
- date: 2026-12-13
  repo: pilot-repo-b
  pr: 25
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Adopted the core gates in a second pilot repository. Merged by fast-forward as eda1a8e.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 20
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Backfilled after the merge. The owner's approval was recorded on the PR as a comment before the merge (delegated-merge rule); merged by fast-forward as df360d2.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 21
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Backfilled after the merge. The owner's approval was recorded on the PR as a comment before the merge (delegated-merge rule); merged by fast-forward as d1a3cba.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 22
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Backfilled after the merge. The owner's approval was recorded on the PR as a comment before the merge (delegated-merge rule); merged by fast-forward as c826245.
```

```yaml
- date: 2026-12-13
  repo: factory-core
  pr: 23
  shadow_verdict: approve
  shadow_risk_tier: always-human
  human_decision: approved-merged
  human_risk_tier: not-recorded
  agree: yes
  note: Backfilled after the merge. The owner's approval was recorded on the PR as a comment before the merge (delegated-merge rule); merged by fast-forward as 85ab0ab.
```
