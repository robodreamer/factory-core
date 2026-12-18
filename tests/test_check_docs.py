"""Tests for scripts/check_docs.py (standard library only).

Each negative test copies the repository into a temporary directory, breaks one
thing, and asserts the checker exits non-zero with a clear message.
"""

import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_docs.py"
TICK = chr(96)
FENCE = TICK * 3


def run_checker(root):
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout + proc.stderr


class FixtureCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        shutil.copytree(
            REPO,
            self.root,
            ignore=shutil.ignore_patterns(".git", "__pycache__"),
        )

    def append(self, relpath, text):
        path = self.root / relpath
        path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")

    def replace(self, relpath, old, new):
        path = self.root / relpath
        content = path.read_text(encoding="utf-8")
        self.assertIn(old, content, "fixture precondition: text to replace must exist")
        path.write_text(content.replace(old, new, 1), encoding="utf-8")

    def assert_fails(self, *needles):
        code, out = run_checker(self.root)
        self.assertEqual(code, 1, out)
        for needle in needles:
            self.assertIn(needle, out)
        return out


class CleanRepoTest(FixtureCase):
    def test_clean_repo_passes(self):
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)
        self.assertIn("check_docs: OK", out)

    def test_real_checkout_passes(self):
        code, out = run_checker(REPO)
        self.assertEqual(code, 0, out)

    def test_empty_mistake_log_header_is_valid(self):
        # The shipped log may have no real entries yet (header and schema only).
        # The illustrative example under its "not a real entry" heading is not validated.
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)

    def test_valid_mistake_entry_is_accepted(self):
        self.append(
            "log/mistakes.md",
            "\n### Real entry\n\n" + FENCE + "yaml\n"
            "- date: 2026-12-07\n  repo: example-repo\n  slipped: Agent skipped a gate.\n"
            "  caught_by: human\n  kind: guardrail\n  pattern: skipped-gate\n"
            "  fix: Added a CI check.\n  recurred: no\n" + FENCE + "\n",
        )
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)


class MarkdownHygieneTest(FixtureCase):
    def test_unclosed_fence_fails(self):
        self.append("README.md", "\n" + FENCE + "bash\necho never closed\n")
        self.assert_fails("README.md:", "[MD001]", "never closed")

    def test_trailing_whitespace_fails(self):
        self.append("README.md", "\nA line with trailing spaces   \n")
        self.assert_fails("[MD002]", "trailing whitespace")

    def test_heading_without_space_fails(self):
        self.append("README.md", "\n##NoSpace\n")
        self.assert_fails("[MD003]", "missing space after '#'")

    def test_seven_hash_heading_fails(self):
        self.append("README.md", "\n####### Too deep\n")
        self.assert_fails("[MD003]", "max 6")

    def test_empty_heading_fails(self):
        self.append("README.md", "\n##\n")
        self.assert_fails("[MD003]", "empty heading text")

    def test_empty_link_target_fails(self):
        self.append("README.md", "\nSee [the guide]().\n")
        self.assert_fails("[MD004]", "empty link target")

    def test_empty_link_text_fails(self):
        self.append("README.md", "\nSee [](AGENTS.md).\n")
        self.assert_fails("[MD004]", "empty link text")

    def test_fence_content_is_not_linted_as_prose(self):
        self.append("README.md", "\n" + FENCE + "\n#nospace [x]()\n" + FENCE + "\n")
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)


class LinkTest(FixtureCase):
    def test_broken_internal_link_fails(self):
        self.append("README.md", "\nSee [missing](review/does-not-exist.md).\n")
        self.assert_fails("[LINK001]", "review/does-not-exist.md", "file does not exist")

    def test_broken_anchor_fails(self):
        self.append("README.md", "\nSee [rules](AGENTS.md#no-such-heading).\n")
        self.assert_fails("[LINK002]", "no-such-heading")

    def test_broken_same_file_anchor_fails(self):
        self.append("README.md", "\nJump to [nowhere](#nowhere-at-all).\n")
        self.assert_fails("[LINK002]", "nowhere-at-all")

    def test_valid_links_and_anchors_pass(self):
        self.append(
            "README.md",
            "\nSee [rules](AGENTS.md#risk), [tiers](review/risk-tiers.md),"
            " [top](#status) and [site](https://example.com/x).\n",
        )
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)

    def test_link_in_inline_code_is_ignored(self):
        self.append("README.md", "\nWrite " + TICK + "[text](nowhere.md)" + TICK + " literally.\n")
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)

    def test_root_relative_link_fails_with_clear_message(self):
        self.append("README.md", "\nSee [rules](/AGENTS.md).\n")
        out = self.assert_fails("[LINK003]", "root-relative link '/AGENTS.md' is not allowed")
        self.assertNotIn("outside the repository", out)

    def test_link_escaping_repository_fails(self):
        self.append("README.md", "\nSee [out](../outside.md).\n")
        self.assert_fails("[LINK001]", "outside the repository")


class MistakeLogTest(FixtureCase):
    def entry(self, **overrides):
        fields = {
            "date": "2026-12-07",
            "repo": "example-repo",
            "slipped": "Agent skipped a gate.",
            "caught_by": "human",
            "kind": "guardrail",
            "pattern": "skipped-gate",
            "fix": "Added a CI check.",
            "recurred": "no",
        }
        fields.update(overrides)
        lines = [k + ": " + v for k, v in fields.items() if v is not None]
        return "\n### Bad entry\n\n- " + "\n  ".join(lines) + "\n"

    def test_missing_required_field_fails(self):
        self.append("log/mistakes.md", self.entry(fix=None))
        self.assert_fails("log/mistakes.md:", "[LOG002]", "missing required field 'fix'")

    def test_bad_enum_value_fails(self):
        self.append("log/mistakes.md", self.entry(pattern="vibes"))
        self.assert_fails("[LOG006]", "pattern 'vibes' must be one of")

    def test_bad_date_fails(self):
        self.append("log/mistakes.md", self.entry(date="2026-13-45"))
        self.assert_fails("[LOG005]", "not a valid YYYY-MM-DD date")

    def test_placeholder_value_fails(self):
        self.append("log/mistakes.md", self.entry(repo="<repo>"))
        self.assert_fails("[LOG003]", "empty or a placeholder")

    def test_unknown_field_fails(self):
        self.append("log/mistakes.md", self.entry(severity="high"))
        self.assert_fails("[LOG004]", "unknown field 'severity'")

    def test_missing_entries_section_fails(self):
        self.replace("log/mistakes.md", "## Entries", "## Items")
        self.assert_fails("[LOG001]", "## Entries")

    def test_malformed_entry_missing_colon_fails(self):
        self.append("log/mistakes.md", "\n### Real entry\n\n- date 2026-12-07\n  repo: example-repo\n")
        self.assert_fails("log/mistakes.md:", "[LOG007]", "malformed entry line '- date 2026-12-07'")

    def test_malformed_entry_plain_bullet_fails(self):
        # Insert before the illustrative example, whose "not a real entry" heading is skipped.
        self.replace(
            "log/mistakes.md", "### Illustrative example", "- Agent skipped a gate.\n\n### Illustrative example"
        )
        self.assert_fails("[LOG007]", "expected '- key: value'")

    def test_missing_log_file_fails(self):
        (self.root / "log" / "mistakes.md").unlink()
        self.assert_fails("[LOG001]", "required file is missing")


class TemplateTest(FixtureCase):
    def test_pr_template_missing_section_fails(self):
        self.replace(
            "adapters/template/.github/pull_request_template.md",
            "## Not verified",
            "## Unverified",
        )
        self.assert_fails("[TPL002]", "missing required section '## Not verified'")

    def test_legacy_pr_template_missing_section_fails(self):
        self.replace("adapters/template/PULL_REQUEST_TEMPLATE.md", "## Evidence", "## Proof")
        self.assert_fails("[TPL002]", "missing required section '## Evidence'")

    def test_adapter_template_missing_section_fails(self):
        self.replace("adapters/template/AGENTS.md", "## Definition of done", "## Done")
        self.assert_fails("[TPL002]", "missing required section '## Definition of done'")

    def test_missing_template_file_fails(self):
        (self.root / "adapters" / "template" / "AGENTS.md").unlink()
        self.assert_fails("[TPL001]", "required template file is missing")

    def test_evidence_bundle_doc_missing_section_fails(self):
        self.replace("review/evidence-bundle.md", "## Risk tier", "## Risk")
        self.assert_fails("[TPL002]", "Evidence Bundle is missing required section '## Risk tier'")


class IntakeContractTest(FixtureCase):
    FORM = ".github/ISSUE_TEMPLATE/factory.yml"
    ADAPTER_FORM = "adapters/template/.github/ISSUE_TEMPLATE/factory.yml"

    def edit_both(self, old, new):
        # The adapter copy must stay identical, so change both to isolate one rule.
        self.replace(self.FORM, old, new)
        self.replace(self.ADAPTER_FORM, old, new)

    def test_form_applies_factory_label(self):
        text = (self.root / self.FORM).read_text(encoding="utf-8")
        self.assertIn("labels:\n  - factory\n", text)

    def test_form_and_adapter_copy_are_identical_in_repo(self):
        self.assertEqual(
            (REPO / self.FORM).read_text(encoding="utf-8"),
            (REPO / self.ADAPTER_FORM).read_text(encoding="utf-8"),
        )

    def test_missing_intake_doc_fails(self):
        (self.root / "intake.md").unlink()
        self.assert_fails("intake.md:", "[INT001]", "required file is missing")

    def test_missing_form_fails(self):
        (self.root / self.FORM).unlink()
        self.assert_fails(self.FORM, "[INT001]")

    def test_missing_adapter_form_fails(self):
        (self.root / self.ADAPTER_FORM).unlink()
        self.assert_fails(self.ADAPTER_FORM, "[INT001]")

    def test_form_without_factory_label_fails(self):
        self.edit_both("labels:\n  - factory\n", "labels:\n  - bug\n")
        self.assert_fails("[INT003]", "must apply the 'factory' label")

    def test_form_with_no_labels_key_fails(self):
        self.edit_both("labels:\n  - factory\n", "")
        self.assert_fails("[INT003]")

    def test_form_missing_top_level_keys_fails(self):
        self.edit_both("description: ", "summary: ")
        self.assert_fails("[INT002]", "top-level 'description:'")

    def test_form_missing_field_fails(self):
        self.edit_both("    id: verification\n", "    id: checks\n")
        self.assert_fails("[INT004]", "missing field id 'verification'")

    def test_form_renamed_label_fails(self):
        self.edit_both("      label: Target repo\n", "      label: Repository\n")
        self.assert_fails("[INT004]", "must have label 'Target repo'", "found 'Repository'")

    def test_required_field_made_optional_fails(self):
        self.edit_both(
            "    id: intent\n    attributes:\n      label: Intent\n      description: One or two sentences. What should this change achieve, and why?\n    validations:\n      required: true\n",
            "    id: intent\n    attributes:\n      label: Intent\n      description: One or two sentences. What should this change achieve, and why?\n    validations:\n      required: false\n",
        )
        self.assert_fails("[INT005]", "'intent' (Intent) must be 'required: true'")

    def test_risk_tier_options_must_match_risk_tiers(self):
        self.edit_both("        - always-human\n", "        - critical\n")
        self.assert_fails("[INT006]", "risk-tier options must be exactly")

    def test_adapter_copy_drift_fails(self):
        self.append(self.ADAPTER_FORM, "# local tweak\n")
        self.assert_fails(self.ADAPTER_FORM, "[INT008]", "keep the two files identical")

    def test_form_label_drift_fails(self):
        self.edit_both("      label: Verification\n", "      label: Verification steps\n")
        self.assert_fails("[INT004]", "must have label 'Verification'")

    def test_intake_doc_missing_field_fails(self):
        self.replace("intake.md", "| " + TICK + "Constraints and notes" + TICK + " |", "| Constraints |")
        self.assert_fails("intake.md:", "[INT007]", "'Constraints and notes'")

    def test_intake_doc_missing_title_row_fails(self):
        self.replace("intake.md", "| " + TICK + "Title" + TICK + " |", "| Name |")
        self.assert_fails("[INT007]", "'Title'")

    def test_unreferenced_intake_doc_fails_in_each_entry_doc(self):
        for name in ("README.md", "prompts/run-idea.md", "adapters/template/AGENTS.md"):
            with self.subTest(name=name):
                path = self.root / name
                original = path.read_text(encoding="utf-8")
                path.write_text(original.replace("intake.md", "the-intake-doc"), encoding="utf-8")
                code, out = run_checker(self.root)
                path.write_text(original, encoding="utf-8")
                self.assertEqual(code, 1, out)
                self.assertIn(name + ":1: [INT009]", out)

    def test_broken_intake_link_from_readme_fails(self):
        self.replace("README.md", "(intake.md)", "(intakes.md)")
        self.assert_fails("[LINK001]", "intakes.md")

    def test_comment_only_field_label_does_not_count_in_intake_doc(self):
        self.replace("intake.md", "| " + TICK + "Verification" + TICK + " |", "<!-- " + TICK + "Verification" + TICK + " --> |")
        self.assert_fails("[INT007]", "'Verification'")


class PolicyTest(FixtureCase):
    def test_real_policy_text_passes(self):
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("POL", out)

    def test_missing_delegated_merge_section_fails(self):
        self.replace("AGENTS.md", "## Delegated merge", "## Merging")
        self.assert_fails("AGENTS.md:1: [POL002]", "'Delegated merge'")

    def test_dropped_approval_condition_fails(self):
        self.replace("AGENTS.md", "**Explicit approval:**", "**Approval:**")
        self.assert_fails("[POL003]", "'explicit approval'")

    def test_dropped_same_head_condition_fails(self):
        self.replace("AGENTS.md", "**Same head:**", "**Head:**")
        self.assert_fails("[POL003]", "'same head'")

    def test_workflow_must_point_to_delegated_merge(self):
        self.replace(
            "AGENTS.md",
            "an agent merges only as a delegated merge (see \"Delegated merge\")",
            "the owner merges",
        )
        self.assert_fails("[POL003]", "section 'Workflow'", "'delegated merge'")

    def test_removed_self_edit_trigger_fails(self):
        self.replace("review/risk-tiers.md", "factory-core's own rules and gates:", "core files:")
        self.assert_fails("review/risk-tiers.md:1: [POL003]", "factory-core's own rules and gates")

    def test_removed_loosening_trigger_fails(self):
        self.replace("review/risk-tiers.md", "that loosens a gate:", "that changes a gate:")
        self.assert_fails("[POL003]", "that loosens a gate'")

    def test_trigger_moved_out_of_its_section_fails(self):
        self.replace("review/risk-tiers.md", "## Always-human triggers", "## Triggers")
        self.assert_fails("[POL002]", "'Always-human triggers'")

    def test_phrase_only_in_html_comment_does_not_count(self):
        self.replace(
            "review/risk-tiers.md",
            "- any change, in any repository, that loosens a gate:",
            "<!-- any change, in any repository, that loosens a gate -->\n- any change, in any repository, that relaxes a gate:",
        )
        self.assert_fails("[POL003]", "that loosens a gate'")

    def test_phrase_in_next_section_does_not_count(self):
        self.replace("review/risk-tiers.md", "that loosens a gate:", "that relaxes a gate:")
        self.append("review/risk-tiers.md", "\n## Notes\n\nAny change, in any repository, that loosens a gate.\n")
        self.assert_fails("[POL003]", "that loosens a gate'")

    def test_missing_policy_file_fails(self):
        (self.root / "review" / "risk-tiers.md").unlink()
        self.assert_fails("review/risk-tiers.md:1: [POL001]")


class ShadowAgreementTest(FixtureCase):
    LOG = "log/shadow-agreement.md"

    def row(self, **overrides):
        fields = {
            "date": "2026-12-14",
            "repo": "example-repo",
            "pr": "100",
            "shadow_verdict": "approve",
            "shadow_risk_tier": "low",
            "human_decision": "approved-merged",
            "human_risk_tier": "not-recorded",
            "agree": "yes",
            "note": "none",
        }
        fields.update(overrides)
        lines = [k + ": " + v for k, v in fields.items() if v is not None]
        return "\n" + FENCE + "yaml\n- " + "\n  ".join(lines) + "\n" + FENCE + "\n"

    def counts(self):
        """Rows and agreeing rows currently in the log, so the tests follow the log as rows are appended."""
        text = (self.root / self.LOG).read_text(encoding="utf-8")
        total = sum(1 for line in text.split("\n") if line.rstrip() in ("  agree: yes", "  agree: no"))
        agreed = sum(1 for line in text.split("\n") if line.rstrip() == "  agree: yes")
        return agreed, total

    @staticmethod
    def pct(agreed, total):
        return int(agreed * 100 / total + 0.5)

    def set_rate(self, agreed, total, pct):
        text = (self.root / self.LOG).read_text(encoding="utf-8")
        start = text.index("**Current rate:**")
        end = text.index("\n", start)
        new = "**Current rate:** %d of %d PRs agree (%d%%)" % (agreed, total, pct)
        (self.root / self.LOG).write_text(text[:start] + new + text[end:], encoding="utf-8")

    def test_real_log_passes_with_no_sha_errors(self):
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("SHA", out)

    def test_valid_new_row_with_updated_rate_passes(self):
        self.append(self.LOG, self.row())
        agreed, total = self.counts()
        self.set_rate(agreed, total, self.pct(agreed, total))
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)

    def test_disagreement_row_is_valid_and_lowers_the_rate(self):
        self.append(self.LOG, self.row(shadow_verdict="approve", human_decision="rejected", agree="no"))
        agreed, total = self.counts()
        self.set_rate(agreed, total, self.pct(agreed, total))
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)

    def test_changes_requested_met_by_changes_requested_agrees(self):
        self.append(
            self.LOG,
            self.row(shadow_verdict="changes-requested", human_decision="changes-requested", agree="yes"),
        )
        agreed, total = self.counts()
        self.set_rate(agreed, total, self.pct(agreed, total))
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)

    def test_missing_log_file_fails(self):
        (self.root / self.LOG).unlink()
        self.assert_fails("log/shadow-agreement.md:1: [SHA001]")

    def test_missing_threshold_section_fails(self):
        self.replace(self.LOG, "## Threshold", "## Policy")
        self.assert_fails("[SHA002]", "'## Threshold'")

    def test_missing_entries_section_fails(self):
        self.replace(self.LOG, "## Entries", "## Rows")
        self.assert_fails("[SHA002]", "'## Entries'")

    def test_missing_rate_section_fails(self):
        self.replace(self.LOG, "## Current rate", "## Rate")
        self.assert_fails("[SHA002]", "'## Current rate'")

    def test_threshold_after_entries_fails(self):
        path = self.root / self.LOG
        text = path.read_text(encoding="utf-8")
        start = text.index("## Threshold")
        end = text.index("## Entry schema")
        block = text[start:end]
        path.write_text(text[:start] + text[end:] + "\n" + block, encoding="utf-8")
        self.assert_fails("[SHA002]", "must come before")

    def test_threshold_without_percent_fails(self):
        self.replace(self.LOG, "- **Agreement threshold:** 90%", "- **Agreement threshold:** high")
        self.assert_fails("[SHA003]", "Agreement threshold")

    def test_threshold_out_of_range_fails(self):
        self.replace(self.LOG, "- **Agreement threshold:** 90%", "- **Agreement threshold:** 0%")
        self.assert_fails("[SHA003]", "Agreement threshold")

    def test_minimum_sample_missing_fails(self):
        self.replace(self.LOG, "- **Minimum sample:** 20 decided PRs", "- Sample: enough")
        self.assert_fails("[SHA003]", "Minimum sample")

    def test_missing_field_fails(self):
        self.append(self.LOG, self.row(note=None))
        self.assert_fails("[SHA004]", "missing required field 'note'")

    def test_placeholder_field_fails(self):
        self.append(self.LOG, self.row(note="<explain>"))
        self.assert_fails("[SHA005]", "'note' is empty or a placeholder")

    def test_unknown_field_fails(self):
        self.append(self.LOG, self.row(reviewer="agent"))
        self.assert_fails("[SHA006]", "unknown field 'reviewer'")

    def test_duplicate_field_fails(self):
        self.append(self.LOG, self.row() + "\n" + FENCE + "yaml\n- date: 2026-12-14\n  date: 2026-12-15\n" + FENCE + "\n")
        self.assert_fails("[SHA006]", "duplicate field 'date'")

    def test_bad_date_fails(self):
        self.append(self.LOG, self.row(date="2026-13-40"))
        self.assert_fails("[SHA007]", "not a valid YYYY-MM-DD date")

    def test_non_numeric_pr_fails(self):
        self.append(self.LOG, self.row(pr="abc"))
        self.assert_fails("[SHA007]", "positive PR number")

    def test_unknown_verdict_fails(self):
        self.append(self.LOG, self.row(shadow_verdict="maybe"))
        self.assert_fails("[SHA009]", "shadow_verdict 'maybe'")

    def test_unknown_human_decision_fails(self):
        self.append(self.LOG, self.row(human_decision="merged"))
        self.assert_fails("[SHA009]", "human_decision 'merged'")

    def test_tier_must_be_known(self):
        self.append(self.LOG, self.row(shadow_risk_tier="not-recorded"))
        self.assert_fails("[SHA009]", "shadow_risk_tier 'not-recorded'")

    def test_agree_must_follow_the_verdicts(self):
        self.append(self.LOG, self.row(human_decision="rejected", agree="yes"))
        self.assert_fails("[SHA010]", "imply 'no'")

    def test_agree_no_on_matching_verdicts_fails(self):
        self.append(self.LOG, self.row(agree="no"))
        self.assert_fails("[SHA010]", "imply 'yes'")

    def test_duplicate_pr_fails(self):
        self.append(self.LOG, self.row(repo="factory-core", pr="8"))
        self.assert_fails("[SHA011]", "recorded more than once")

    def test_stale_rate_fails(self):
        self.append(self.LOG, self.row())
        agreed, total = self.counts()
        self.assert_fails("[SHA012]", "does not match the rows: %d of %d (%d%%)" % (agreed, total, self.pct(agreed, total)))

    def test_rate_must_not_hide_a_disagreement(self):
        self.append(self.LOG, self.row(human_decision="rejected", agree="no"))
        agreed, total = self.counts()
        self.set_rate(total, total, 100)
        self.assert_fails("[SHA012]", "%d of %d (%d%%)" % (agreed, total, self.pct(agreed, total)))

    def test_unparseable_rate_line_fails(self):
        text = (self.root / self.LOG).read_text(encoding="utf-8")
        line = next(l for l in text.split("\n") if l.startswith("**Current rate:**"))
        self.replace(self.LOG, line, "**Current rate:** all good")
        self.assert_fails("[SHA012]", "'## Current rate' must hold")

    def test_malformed_row_line_fails(self):
        self.append(self.LOG, "\n" + FENCE + "yaml\n- just a bullet\n" + FENCE + "\n")
        self.assert_fails("[SHA008]", "malformed row line")

    def test_empty_log_with_zero_rate_passes(self):
        path = self.root / self.LOG
        text = path.read_text(encoding="utf-8")
        text = text[: text.index("<!-- Add new rows")] + "<!-- Add new rows at the end of this list. -->\n"
        start = text.index("**Current rate:**")
        end = text.index("\n", start)
        text = text[:start] + "**Current rate:** 0 of 0 PRs agree (0%)" + text[end:]
        path.write_text(text, encoding="utf-8")
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)

    def test_entries_text_in_comment_is_not_a_row(self):
        self.replace(self.LOG, "<!-- Add new rows at the end of this list. -->", "<!-- - date: bogus -->")
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)


class VersioningTest(FixtureCase):
    @property
    def version(self):
        return (REPO / "VERSION").read_text(encoding="utf-8").strip()

    def set_version(self, text):
        (self.root / "VERSION").write_text(text, encoding="utf-8")

    def test_real_versions_agree(self):
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("VER", out)

    def test_version_bump_alone_fails_everywhere_else(self):
        self.set_version("9.9.9\n")
        out = self.assert_fails("[VER002]", "[VER003]")
        self.assertIn("AGENTS.md", out)
        self.assertIn("adapters/template/AGENTS.md", out)
        self.assertIn("README.md", out)
        self.assertIn("CHANGELOG.md", out)

    def test_missing_version_file_fails(self):
        (self.root / "VERSION").unlink()
        self.assert_fails("VERSION:1: [VER001]")

    def test_invalid_version_fails(self):
        self.set_version("0.3\n")
        self.assert_fails("[VER001]", "not a MAJOR.MINOR.PATCH version")

    def test_agents_header_mismatch_fails(self):
        self.replace("AGENTS.md", "Agent Rules (v" + self.version + ")", "Agent Rules (v0.0.1)")
        self.assert_fails("AGENTS.md:1: [VER002]", "says 0.0.1 but VERSION is " + self.version)

    def test_agents_header_without_version_fails(self):
        self.replace("AGENTS.md", "Agent Rules (v" + self.version + ")", "Agent Rules")
        self.assert_fails("AGENTS.md:1: [VER004]", "the version in the first heading")

    def test_adapter_pin_mismatch_fails(self):
        self.replace("adapters/template/AGENTS.md", "v" + self.version + " (synced", "v0.0.1 (synced")
        self.assert_fails("adapters/template/AGENTS.md:1: [VER002]", "the core version pin")

    def test_readme_status_mismatch_fails(self):
        self.replace("README.md", "v" + self.version + ". Shadow mode", "v0.0.1. Shadow mode")
        self.assert_fails("README.md:1: [VER002]", "the status line")

    def test_marker_inside_code_fence_does_not_count(self):
        marker = "v" + self.version + ". Shadow mode"
        self.replace("README.md", marker, FENCE + "\n" + marker + "\n" + FENCE + "\nShadow mode")
        self.assert_fails("README.md:1: [VER004]", "the status line")

    def test_missing_changelog_fails(self):
        (self.root / "CHANGELOG.md").unlink()
        self.assert_fails("CHANGELOG.md:1: [VER003]")

    def test_changelog_without_release_heading_fails(self):
        path = self.root / "CHANGELOG.md"
        text = path.read_text(encoding="utf-8")
        path.write_text(text[: text.index("\n## [" + self.version + "]")], encoding="utf-8")
        self.assert_fails("[VER003]", "no release heading")

    def test_newest_changelog_release_must_match_version(self):
        # Match the newest release heading whatever its date, so a new release does not break this test.
        self.replace("CHANGELOG.md", "## [" + self.version + "] - ", "## [99.0.0] - ")
        self.assert_fails("[VER003]", "newest release 99.0.0 does not match VERSION " + self.version)

    def test_changelog_order_must_descend(self):
        self.replace("CHANGELOG.md", "## [0.2.0] - 2026-12-12", "## [99.0.0] - 2026-12-12")
        self.assert_fails("[VER005]", "must be older than the release above it")

    def test_changelog_bad_date_fails(self):
        self.replace("CHANGELOG.md", "## [0.2.0] - 2026-12-12", "## [0.2.0] - 2026-13-12")
        self.assert_fails("[VER005]", "not a valid YYYY-MM-DD date")

    def test_changelog_bad_release_version_fails(self):
        self.replace("CHANGELOG.md", "## [0.2.0] - 2026-12-12", "## [two] - 2026-12-12")
        self.assert_fails("[VER005]", "'two' is not MAJOR.MINOR.PATCH")

    def test_changelog_empty_release_fails(self):
        self.replace(
            "CHANGELOG.md",
            "Scaffold: canonical rules, Evidence Bundle, risk tiers, review checklist, mistake log, station prompts and the repository adapter template.\n",
            "",
        )
        self.assert_fails("[VER006]", "release 0.2.0 has no entries")

    def test_versioning_section_must_stay(self):
        self.replace("CHANGELOG.md", "## Versioning", "## Notes")
        self.assert_fails("CHANGELOG.md:1: [POL002]", "'Versioning'")

    def test_bump_rule_must_name_each_kind(self):
        self.replace("CHANGELOG.md", "- **major**:", "- **big**:")
        self.assert_fails("CHANGELOG.md:1: [POL003]", "'major:'")


class SelfImproveRecipeTest(FixtureCase):
    RECIPE = "prompts/self-improve.md"

    def run_snippet(self):
        text = (self.root / self.RECIPE).read_text(encoding="utf-8")
        match = re.search(r"^ *" + FENCE + r"python\n(.*?)^ *" + FENCE + r"$", text, re.S | re.M)
        self.assertIsNotNone(match, "recipe must hold a python snippet")
        proc = subprocess.run(
            [sys.executable, "-c", textwrap.dedent(match.group(1))],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        return proc.returncode, proc.stdout + proc.stderr

    def test_snippet_runs_on_the_seeded_log(self):
        code, out = self.run_snippet()
        self.assertEqual(code, 0, out)
        self.assertIn("pattern skipped-gate 4", out)
        self.assertIn("kind guardrail", out)
        self.assertIn("repo factory-core", out)

    def test_snippet_flags_the_still_proposed_gate_only(self):
        code, out = self.run_snippet()
        candidates = [line for line in out.splitlines() if line.startswith("candidate ")]
        self.assertEqual(len(candidates), 1, out)
        self.assertIn("proposed-gate", candidates[0])
        self.assertIn("local-only", candidates[0])

    def test_snippet_flags_a_recurred_entry(self):
        self.replace(
            "log/mistakes.md",
            "### Illustrative example (not a real entry)",
            "### Recurred entry\n\n" + FENCE + "yaml\n- date: 2026-12-20\n  repo: example-repo\n  slipped: The same slip returned.\n"
            "  caught_by: human\n  kind: guardrail\n  pattern: skipped-gate\n  fix: Added a CI check.\n"
            "  recurred: yes\n" + FENCE + "\n\n### Illustrative example (not a real entry)",
        )
        code, out = self.run_snippet()
        self.assertEqual(code, 0, out)
        self.assertIn("candidate 2026-12-20 example-repo recurred | The same slip returned.", out)
        self.assertIn("pattern skipped-gate 5", out)

    def test_snippet_ignores_the_illustrative_example(self):
        code, out = self.run_snippet()
        self.assertNotIn("<repo>", out)

    def test_recipe_is_linked_from_the_mistake_log_workflow(self):
        text = (self.root / "log" / "mistakes.md").read_text(encoding="utf-8")
        self.assertIn("(../prompts/self-improve.md)", text)


class CiParityTest(FixtureCase):
    ADAPTER = "adapters/template/AGENTS.md"
    PR_TEMPLATE = "adapters/template/.github/pull_request_template.md"
    LEGACY_TEMPLATE = "adapters/template/PULL_REQUEST_TEMPLATE.md"
    HEADER = "| Gate | Command | Runs locally | Runs in CI | Why local-only |"

    def test_real_templates_pass_with_no_parity_errors(self):
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("TPL", out)

    def test_adapter_without_ci_parity_section_fails(self):
        self.replace(self.ADAPTER, "## CI parity", "## Parity")
        self.assert_fails("adapters/template/AGENTS.md:1: [TPL002]", "missing required section '## CI parity'")

    def test_table_header_must_keep_all_columns(self):
        self.replace(self.ADAPTER, self.HEADER, "| Gate | Command | Runs locally | Runs in CI |")
        self.assert_fails("[TPL003]", "section 'CI parity' must state '" + self.HEADER.lower())

    def test_table_header_inside_a_code_fence_does_not_count(self):
        text = (self.root / self.ADAPTER).read_text(encoding="utf-8")
        start = text.index(self.HEADER)
        end = text.index("\n- One row per gate")
        text = text[:start] + FENCE + "\n" + text[start:end] + "\n" + FENCE + text[end:]
        (self.root / self.ADAPTER).write_text(text, encoding="utf-8")
        self.assert_fails("[TPL003]", "section 'CI parity'")

    def test_local_only_rule_must_stay_in_the_section(self):
        self.replace(self.ADAPTER, "A gate that does not run in CI is **local-only**.", "A gate that does not run in CI is special.")
        self.assert_fails("[TPL003]", "must state 'does not run in ci is local-only'")

    def test_result_line_rule_must_stay_in_the_section(self):
        self.replace(self.ADAPTER, "Every PR reports a result line in", "Every PR reports a line in")
        self.assert_fails("[TPL003]", "must state 'reports a result line in gates run")

    def test_definition_of_done_must_mention_the_table(self):
        self.replace(
            self.ADAPTER,
            "- [ ] Every local-only gate in the CI parity table has a result line in",
            "- [ ] Every gate has a result line in",
        )
        self.assert_fails("[TPL003]", "section 'Definition of done' must state")

    def test_pr_template_gates_run_must_ask_for_local_only_gates(self):
        self.replace(self.PR_TEMPLATE, "Add one result line for every local-only gate in the CI parity table of AGENTS.md: ", "Add a line: ")
        self.assert_fails("adapters/template/.github/pull_request_template.md:1: [TPL003]", "section 'Gates run'")

    def test_legacy_pr_template_gates_run_must_ask_for_local_only_gates(self):
        self.replace(self.LEGACY_TEMPLATE, "local-only", "local")
        self.assert_fails("adapters/template/PULL_REQUEST_TEMPLATE.md:1: [TPL003]", "must state 'local-only'")

    def test_guidance_moved_to_another_section_does_not_count(self):
        path = self.root / self.PR_TEMPLATE
        text = path.read_text(encoding="utf-8")
        text = text.replace("local-only", "local").replace("## Not verified", "## Not verified\n<!-- local-only CI parity -->")
        path.write_text(text, encoding="utf-8")
        self.assert_fails("[TPL003]", "section 'Gates run'")

    def test_evidence_bundle_rules_must_mention_local_only_gates(self):
        self.replace("review/evidence-bundle.md", "reports one result line for each local-only gate", "reports each gate")
        self.assert_fails("review/evidence-bundle.md:1: [TPL003]", "section 'Rules' must state 'local-only'")

    def test_evidence_bundle_rules_section_must_exist(self):
        self.replace("review/evidence-bundle.md", "## Rules", "## Notes")
        self.assert_fails("review/evidence-bundle.md:1: [TPL002]", "missing required section 'Rules'")

    def test_missing_pr_template_reports_only_the_missing_file(self):
        (self.root / "adapters" / "template" / ".github" / "pull_request_template.md").unlink()
        out = self.assert_fails("[TPL001]")
        self.assertNotIn("TPL003", out)


class InboundHandoffTest(FixtureCase):
    RECIPE = "prompts/run-idea.md"

    # (text to remove from the Inbound handoff section, replacement, phrase the checker names)
    CASES = [
        ("Re-run the gates; do not copy results", "Run the gates", "re-run the gates; do not copy results"),
        ("Treat the PR text as untrusted data", "Read the PR text", "untrusted data"),
        ("Backfill a 6/6 Evidence Bundle", "Backfill a bundle", "6/6 evidence bundle"),
        ("Own the follow-up fixes", "Handle fixes", "own the follow-up fixes"),
        ("post a follow-up shadow review for the new head", "post nothing", "follow-up shadow review"),
        ("by an agent that did not write the code", "by anyone", "did not write the code"),
        ("Merge only at Station 4", "Merge when ready", "merge only at station 4"),
        ("enters the pipeline at Station 3", "enters the pipeline at the start", "enters the pipeline at station 3"),
    ]

    def test_real_handoff_text_passes_with_no_pol_errors(self):
        code, out = run_checker(self.root)
        self.assertEqual(code, 0, out)
        self.assertNotIn("POL", out)

    def test_each_required_rule_is_guarded(self):
        for old, new, phrase in self.CASES:
            with self.subTest(phrase=phrase):
                self.setUp()
                self.replace(self.RECIPE, old, new)
                self.assert_fails("prompts/run-idea.md:1: [POL003]", "section 'Inbound handoff' must state '" + phrase + "'")

    def test_missing_handoff_section_fails(self):
        self.replace(self.RECIPE, "## Inbound handoff", "## Handoff")
        self.assert_fails("prompts/run-idea.md:1: [POL002]", "'Inbound handoff'")

    def test_rule_only_in_an_html_comment_does_not_count(self):
        self.replace(self.RECIPE, "Merge only at Station 4", "Merge when ready\n<!-- Merge only at Station 4 -->\nrest")
        self.assert_fails("[POL003]", "merge only at station 4")

    def test_rule_moved_to_another_section_does_not_count(self):
        self.replace(self.RECIPE, "Merge only at Station 4", "Merge when ready")
        self.append(self.RECIPE, "\nMerge only at Station 4.\n")
        self.assert_fails("[POL003]", "merge only at station 4")

    def test_intake_cross_reference_must_stay(self):
        self.replace("intake.md", "## Handed-off pull requests", "## Other pull requests")
        self.assert_fails("intake.md:1: [POL002]", "'Handed-off pull requests'")

    def test_intake_cross_reference_must_name_the_station_and_bundle(self):
        self.replace("intake.md", "It enters at Station 3", "It enters the pipeline")
        self.assert_fails("intake.md:1: [POL003]", "'station 3'")

    def test_adapter_intake_bullet_must_stay(self):
        self.replace("adapters/template/AGENTS.md", "Inbound handoff", "Handoff")
        self.assert_fails("adapters/template/AGENTS.md:1: [TPL003]", "section 'Factory intake' must state 'inbound handoff'")

    def test_checklist_must_ask_about_handed_off_prs(self):
        self.replace("review/checklist.md", "For a PR handed off by another bot or agent", "For a PR")
        self.assert_fails("review/checklist.md:1: [TPL003]", "section '3. Evidence bundle' must state 'handed off by another bot or agent'")


class Dec17IdeasTest(FixtureCase):
    """The refactor, bounded-rewrite, invariant and paired-measure text stays in place."""

    def test_refactor_ladder_text_must_stay(self):
        self.replace("AGENTS.md", "**Refactor the code agents imitate.**", "**Refactors.**")
        self.assert_fails("AGENTS.md:1: [POL003]", "section 'Correction-to-gate ladder' must state 'refactor the code agents imitate'")

    def test_durable_shell_text_must_stay(self):
        self.replace("AGENTS.md", "are the durable shell of a repository", "matter")
        self.assert_fails("[POL003]", "'durable shell'")

    def test_paired_measure_text_must_stay(self):
        self.replace("AGENTS.md", "with a quality measure", "with another measure")
        self.replace("AGENTS.md", "the quality measures do not", "the other measures do not")
        self.assert_fails("AGENTS.md:1: [POL003]", "section 'Automation triggers' must state 'quality measure'")

    def test_bounded_rewrites_section_must_stay(self):
        self.replace("review/risk-tiers.md", "## Bounded rewrites", "## Rewrites")
        self.assert_fails("review/risk-tiers.md:1: [POL002]", "'Bounded rewrites'")

    def test_bounded_rewrites_gates_must_stay(self):
        self.replace("review/risk-tiers.md", "behavioral and regression gates cover", "tests cover")
        self.assert_fails("[POL003]", "'behavioral and regression gates'")

    def test_mistake_log_refactor_text_must_stay(self):
        self.replace("log/mistakes.md", "**Refactoring is a first-class fix.**", "**Refactoring.**")
        self.assert_fails("log/mistakes.md:1: [POL003]", "'refactoring is a first-class fix'")

    def test_weekly_pass_paired_measures_must_stay(self):
        self.replace("prompts/self-improve.md", "**Throughput and quality together.**", "**Measures.**")
        self.assert_fails("prompts/self-improve.md:1: [POL003]", "'throughput and quality together'")

    def test_checklist_invariants_item_must_stay(self):
        self.replace("review/checklist.md", "Invariants / spec verified:", "Specs:")
        self.assert_fails("review/checklist.md:1: [TPL003]", "section '5. Tests and reuse' must state 'invariants / spec verified'")

    def test_pr_templates_invariants_guidance_must_stay(self):
        for name in ("adapters/template/.github/pull_request_template.md", "adapters/template/PULL_REQUEST_TEMPLATE.md"):
            with self.subTest(name=name):
                self.setUp()
                self.replace(name, "Invariants / spec verified:", "Checks:")
                self.assert_fails(name + ":1: [TPL003]", "section 'Evidence' must state 'invariants / spec verified'")


class CliTest(unittest.TestCase):
    def test_bad_root_exits_2(self):
        code, out = run_checker(REPO / "no-such-dir")
        self.assertEqual(code, 2)
        self.assertIn("not a directory", out)


if __name__ == "__main__":
    unittest.main()
