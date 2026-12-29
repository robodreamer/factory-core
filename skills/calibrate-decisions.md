# Skill: Calibrate Decisions Before Expanding Autonomy

The owner stays involved while the project's [design principles](design-principles.md) and [project goals](project-goals.md) are being written, and approves every design decision until that kind of decision is calibrated.

## Steps
1. **Define the scope.** Name one kind of decision in one project or subsystem (for example, choosing between two internal implementations). Before collecting results, the owner fixes the minimum number of decisions and the agreement rate required.
2. **Record independently.** For each decision, the agent writes down its proposed choice, the principles and goals it used, and its evidence, before seeing the owner's choice. It does not act on the proposal unless the owner agrees.
3. **Compare with the owner.** The owner records their own choice and whether the two agree. Keep these sanitized records in the issue or pull request: date, decision kind, agent choice, owner choice, agree or disagree, and the reason for any disagreement.
4. **Learn from disagreements.** Turn each disagreement into a clearer principle or goal, or into a check when the error can be detected mechanically. Start a new evaluation after a material change to the principles or goals.
5. **Expand only with approval.** When the sample and agreement meet the limits fixed beforehand, the owner may expand autonomy for that kind of decision in a separate approved change. If either limit is missed, or evidence is missing, keep the owner in the loop.
6. **Return to supervision.** The owner keeps sampling later decisions. A repeated disagreement, a violated principle, or a material change to the project returns that kind of decision to step 2.

This does not change [review/risk-tiers.md](../review/risk-tiers.md) or the delegated-merge rules in [AGENTS.md](../AGENTS.md). PR review agreement is still measured separately in [log/shadow-agreement.md](../log/shadow-agreement.md). Agents never grant themselves more autonomy.
