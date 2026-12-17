# Prompt: Measure Against a Baseline

Use this when a change is meant to improve a measurable result: speed, memory, accuracy, error rate, test coverage, build time, or any number the plan names as its success measure. It ties to the **Success measure** field in `prompts/plan.md`: the plan says what will be measured, and this prompt says how to measure it honestly. Inspired by the metric-driven improvement and benchmark-checking ideas in pstack (MIT, https://github.com/cursor/plugins/tree/main/pstack); written for factory-core.

## Inputs
- The approved plan, including its success measure.
- The repository's adapter `AGENTS.md` and `.factory/verification.md`, if present.

## Steps

1. **Fix the measure before changing anything.** Write down the metric, how it is measured (command, input, environment), the target, and what counts as noise. If the plan's success measure is vague, make it measurable first.
2. **Record the baseline.** Measure the current code on the same commit, inputs and environment you will use afterwards. Repeat the measurement several times and record the spread, not only one value.
3. **Change one thing at a time.** Make one candidate change, measure it the same way, and compare with the baseline.
4. **Keep or discard on the numbers.** Keep a change only if it improves the metric by more than the noise. Otherwise revert it and try the next idea. Commit each accepted improvement separately so the history shows what helped.
5. **Check the number means what you think.** Before trusting or reporting it:
   - the measurement includes the work that matters end to end, not only a small part;
   - the result is not limited by something else (setup time, caching, a warm start, a different input size);
   - repeated runs agree within the recorded spread;
   - correctness still holds: the gates and relevant tests pass on the improved version.
6. **Stop** when the target is met, when several honest attempts in a row bring no improvement, or when further gains would widen scope or hurt correctness.
7. **Report** in the Evidence Bundle: the baseline and its spread, each accepted change with its measurement, the final value, the command used, and what was not measured.

## Rules
- Never compare measurements taken with different inputs, environments or methods without saying so.
- Do not weaken tests or change the metric to make a result look better.
- Keep it generic: no local paths outside the repository, credentials or company details.
