"""Tests for scripts/check_docs.py (standard library only).

Each negative test copies the repository into a temporary directory, breaks one
thing, and asserts the checker exits non-zero with a clear message.
"""

import shutil
import subprocess
import sys
import tempfile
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


class CliTest(unittest.TestCase):
    def test_bad_root_exits_2(self):
        code, out = run_checker(REPO / "no-such-dir")
        self.assertEqual(code, 2)
        self.assertIn("not a directory", out)


if __name__ == "__main__":
    unittest.main()
