# Prompt: Keep a Decision Trail (optional)

Use this for long-running, multi-phase or unattended agent work, where the owner will review decisions after the fact. It is optional: ordinary PRs are covered by the Evidence Bundle. Inspired by the decision-trail idea in pstack (MIT, https://github.com/cursor/plugins/tree/main/pstack); written for factory-core.

## Where it goes
Write the trail to a file on the working branch, for example `.factory/decisions/<branch>.tsv`, or attach it to the PR. Commit it when a reviewer needs it to trust the result; otherwise keep it local and summarize it in the Evidence Bundle.

## Format
A tab-separated table with a header row and one row per decision:

```text
time	step	decision	why	evidence	result
<ISO time>	<step or station>	<what was decided>	<reason>	<command, output, link or file>	<kept, reverted, blocked>
```

## Steps
1. Start the trail when the run begins, with the goal and the plan.
2. Add a row whenever you choose between options, change direction, skip a step, revert work, or hit a blocker. Record the evidence that supports the decision, not only the conclusion.
3. Record failed attempts too, so the reviewer can see what was tried.
4. At the end, read the trail back: check that each kept decision has evidence, and mention open questions in the Evidence Bundle under `Not verified` or in the PR.

## Rules
- The trail records decisions; it does not replace gates, evidence or review.
- Keep it generic: no credentials, private links, local paths outside the repository or company details.
