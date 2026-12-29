# Skill: Project Goals

Use this skill to define and maintain how success is measured for the whole project and for each subsystem. The owner fills in and approves the project copy at `.factory/project/project-goals.md` in the adopting repository.

## When to use
Read the project copy before choosing between ideas, setting the success measure of a plan, or judging whether a change helped.

## Steps
1. Ask the owner for the outcome the project should achieve and what is explicitly out of scope.
2. For the overall project and for every subsystem, name a measure, its current baseline, its target, and the command, test or observation that measures it. If a baseline is unknown, record that and measure it before claiming an improvement.
3. Connect each subsystem goal to an overall goal, and name any limit that must not get worse (for example correctness, reliability or resource use).
4. Propose changes when the owner's priorities change. Only the owner approves changes to goals or targets; do not change a target after seeing a result in order to make that result pass.

## Template

```markdown
### Overall project
- Outcome: <what success looks like>
- Measure: <metric or observable result>
- Baseline: <current value and how it was measured>
- Target: <desired value>
- Measure with: <command, test or observation>
- Out of scope: <what this project does not optimize for>

### Subsystems
| Subsystem | Measure | Baseline | Target | Measure with | Supports | Must not worsen |
| --- | --- | --- | --- | --- | --- | --- |
| <subsystem> | <metric> | <value> | <value> | <command> | <overall goal> | <limit> |
```
