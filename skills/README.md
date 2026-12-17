# Skills

Reusable procedures that any coding agent can follow, kept as plain Markdown so no agent or provider is required to use them.

In factory-core these procedures live in `prompts/`, next to the station recipes that call them. This folder is the index: it lists each procedure, when to use it, and where it lives. Nothing here is copied, so there is one source for each procedure.

| Procedure | Use it when | File |
| --- | --- | --- |
| Create a project verification guide | A repository has no written way for an agent to run, drive and check it | [prompts/verification-guide.md](../prompts/verification-guide.md) |
| Maintain the verification guide | The code, commands or features changed since the guide was written | [prompts/maintain-verification-guide.md](../prompts/maintain-verification-guide.md) |
| Measure against a baseline | A change is meant to improve a measurable result | [prompts/measure-against-baseline.md](../prompts/measure-against-baseline.md) |
| Keep a decision trail (optional) | Long-running, multi-phase or unattended work | [prompts/decision-trail.md](../prompts/decision-trail.md) |
| Audit agent-facing prose | Rules, skills or prompts grew, or a new model is adopted | [prompts/audit-prose.md](../prompts/audit-prose.md) |

The verification guide, the baseline measurement and the decision trail are inspired by ideas in pstack (MIT, https://github.com/cursor/plugins/tree/main/pstack). They are written for factory-core, and pstack is not a dependency.
