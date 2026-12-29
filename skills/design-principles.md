# Skill: Design Principles

Use this skill to create and maintain the durable principles an agent uses to make decisions for the project's owner. The owner fills in and approves the project copy at `.factory/project/design-principles.md` in the adopting repository. Any coding agent can read these plain Markdown files.

## When to use
Read the project copy before making a design choice, comparing alternatives, or changing a priority. Revisit it when the owner disagrees with an agent's decision.

## Steps
1. Ask the owner which recurring decisions matter most, and start with only the principles they can state clearly.
2. Write each principle as a decision rule: what to prefer, what it costs, and when an exception applies. Leave out instructions that a type, lint rule or test can enforce; use the correction-to-gate ladder in [AGENTS.md](../AGENTS.md) for those.
3. State the order in which conflicting principles win. Propose updates through a pull request; only the owner approves changes to the principles.
4. Apply the approved principles to new decisions. Ask the owner when principles conflict without a stated order, when a decision is not covered, or when the project copy is still unapproved.

## Template

```markdown
### Principle 1: <short name>
- Prefer: <choice>
- Over: <alternative and the trade-off accepted>
- Because: <durable reason>
- Exceptions: <when to choose differently, or none>

### Priority when principles conflict
<ordered list of principles, or ask the owner>
```
