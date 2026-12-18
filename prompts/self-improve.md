# Recipe: Self-Improve (Mistakes to Gates)

Use this for the weekly pass over `log/mistakes.md` (see "Workflow" there), or any time the log changes. It turns recurring or still-proposed gates into `factory` issues on `factory-core`, so the next improvement enters the pipeline through intake instead of from memory. The schedule itself (when this runs) belongs to the watcher, not the core.

This recipe only **files issues**. It never starts the work, opens a PR or merges; the issues then follow `intake.md` and `prompts/run-idea.md` like any other.

## Inputs
- `log/mistakes.md`: the entries to read (schema in that file).
- `log/shadow-agreement.md`: rows with `agree: no`, each of which must also have a mistake-log entry.
- The issues already on the repository, open and closed.
- `intake.md` (issue format), `review/risk-tiers.md` (risk tier) and the correction-to-gate ladder in `AGENTS.md`.

## Steps
1. **Validate first.** Run `python3 scripts/check_docs.py`. Stop and fix the log if it fails; a malformed log gives wrong counts.
2. **Count and select.** Run the snippet below from the repository root. It prints the entry counts by kind, pattern and repo, and a `candidate` line for every entry that either has `recurred: yes` or whose `fix` still says it is proposed or not yet implemented.

   ```python
   import collections
   import re
   import sys

   sys.path.insert(0, "scripts")
   import check_docs

   lines = open("log/mistakes.md", encoding="utf-8").read().split("\n")
   start = next(i for i, line in enumerate(lines) if line.strip() == "## Entries")
   rows = [entry for _, entry in check_docs.parse_entries(lines, start + 1)]
   for field in ("kind", "pattern", "repo"):
       counts = collections.Counter(row.get(field, "?") for row in rows)
       for value, n in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
           print(field, value, n)
   for row in rows:
       reasons = []
       if row.get("recurred") == "yes":
           reasons.append("recurred")
       if re.search(r"\b(proposed|not yet implemented)\b", row.get("fix", ""), re.IGNORECASE):
           reasons.append("proposed-gate")
       if reasons:
           print("candidate", row["date"], row["repo"], "+".join(reasons), "|", row["slipped"])
   ```

3. **Add the disagreements.** For every row in `log/shadow-agreement.md` with `agree: no` that has no matching mistake-log entry, add a candidate and log the entry first (it is a slip too).
4. **Check it is not already filed.** List the issues, then compare each candidate with their titles and bodies:

   ```bash
   gh issue list --repo <owner>/factory-core --label factory --state all --limit 200 \
     --json number,title,state,stateReason
   ```

   - An open issue, or one closed as completed, that covers the same gate: **do not file**. Note the number. If a closed-as-completed issue exists but the entry still says "proposed", flag the stale entry for the owner instead of filing again.
   - An issue closed as "not planned": **do not file**; the owner already declined it. Mention it in the report.
   - Nothing matches: it is a new issue.
5. **Write a bounded brief per new issue** (at most 3 per run; list the rest in the report): the **evidence** (entry dates and generic repo names), the **likely cause**, the **bounded change** and the **test** that keeps it fixed. Pick the strongest fix on the correction-to-gate ladder in `AGENTS.md`. When the pattern comes from agents copying confusing or duplicated code, a bounded refactor or rewrite of that code is a first-class candidate for the bounded change, alongside a gate or a rule; do not answer it with another `AGENTS.md` line by default. Look at the owner's habits too, not only the agents' (patterns such as `skipped-gate`).
6. **Draft the issue in the intake format.** Title `FC-<n>: <outcome>`, where `<n>` is one more than the highest `FC-` number among all issues. The body uses the `Factory task` form headings (`### Intent`, `### Target repo`, `### Target files`, `### Scope and acceptance criteria`, `### Risk tier`, `### Verification`, `### Constraints and notes`). Map the brief onto them: cause and change into Intent, evidence into Constraints and notes, bounded change into Scope, the test into Verification. The risk tier is at least `always-human` when the change touches `scripts/check_*`, `.github/`, `AGENTS.md`, `intake.md`, `review/` or `VERSION` (see `review/risk-tiers.md`); round up when unsure.
7. **Privacy scan, then file.** Scan each body for company or employer names, private emails, local paths and private links; keep it generic. File with `gh issue create --repo <owner>/factory-core --label factory --title "<title>" --body-file <file>`. If this run has no owner authorization to create issues, stop at the drafts and hand them over instead.
8. **Report.** List what was filed (number, URL, one line), what was skipped as already filed or declined, any stale entry, and the counts from step 2.

## Rules
- File issues only on the repository that owns the log. One issue per gate, never one per entry.
- Never merge, never open a PR and never start the work from this recipe.
- Never edit `log/mistakes.md` entries to make a count look better; a fixed slip stays in the log with its `recurred` value.
- Keep every issue generic: no company details, private emails, local paths or private links.

## Also check in the weekly pass

- **Prose growth.** If rules, skills or prompts in the core grew since the last pass, or the same instruction keeps being repeated, propose a `factory` issue to run `prompts/audit-prose.md`.
- **Automation readiness.** If an issue asks for a new automated trigger (a schedule, watcher or event), check "Automation triggers" in `AGENTS.md` first. If the loop is still low trust, propose the loop improvement instead of the trigger.
- **Throughput and quality together.** Judge each automation step on both kinds of measure, not on the PR count alone:
  - **Throughput:** meaningful shipped changes in the period (changes that delivered an improvement or a release worth recording), with the raw PR count only as context.
  - **Quality:** regressions, reverts and hotfixes, new and repeated (`recurred: yes`) entries in `log/mistakes.md`, human fix-ups after review, and the shadow agreement rate in `log/shadow-agreement.md`.

  Report both side by side for the period before and after the step. More PRs with more regressions or repeated slips is not progress.
