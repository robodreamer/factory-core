# Coordinated Projects

An optional later-stage layout, for when a single project's loop is already trusted and its decisions have been calibrated with [skills/calibrate-decisions.md](../skills/calibrate-decisions.md). It works with any agent provider that can read plain files.

- **Coordinator project:** works with the owner on research and direction, using the three decision skills. It breaks work into tasks, assigns them to specialized projects, and resolves conflicts between them or brings those conflicts to the owner.
- **Specialized projects:** each owns one area, for example implementation or performance. Each receives a bounded task with the relevant principles and subsystem goals, and returns evidence against those goals.
- **Collaborators:** the owner decides who joins and what each person or agent may access. Give access only to the projects needed, and never share access across the work boundary. Collaborators use the same gates, evidence and risk tiers.
- **Shared rules:** all projects read the same committed principles, goals and adapters. Handoffs are written as short tasks with links to those files, not as new copies of the rules.
- **Enforcement:** keep prose minimal. Prefer the earliest mechanical check, and use [prompts/audit-prose.md](../prompts/audit-prose.md) and [scripts/prune_skills.py](../scripts/prune_skills.py) to remove instructions that checks already enforce.

Neither the coordinator nor a specialized project gains merge rights or wider autonomy from this layout. The existing risk tiers, evidence requirements and human approvals still apply.
