"""Tests for scripts/check_evidence_bundle.py and the evidence-bundle workflow (standard library only).

Only generic example text is used. Fixtures are built in memory or in a
temporary directory.
"""

import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_evidence_bundle.py"
WORKFLOW = REPO / ".github" / "workflows" / "evidence-bundle.yml"

sys.path.insert(0, str(REPO / "scripts"))
import check_evidence_bundle as eb  # noqa: E402  (path set up above)

TICK = chr(96)
TICKS = TICK * 3

FILLED = {
    "Intent": "Add a gate that checks the PR description (issue 1).",
    "What changed": "New script and tests.",
    "Gates run": "unit tests: 10 passed; docs check: OK.",
    "Evidence": "Output of the checker on a sample body: OK.",
    "Risk tier": "always-human: touches CI configuration.",
    "Not verified": "Nothing outside the sample bodies.",
}


def bundle(overrides=None, level="##", skip=()):
    """Build a PR body from the six sections, with per-section overrides."""
    values = dict(FILLED)
    values.update(overrides or {})
    parts = ["Preamble text that is not part of any section.", ""]
    for name in eb.SECTIONS:
        if name in skip:
            continue
        parts += [f"{level} {name}", values[name], ""]
    return "\n".join(parts)


def codes(errors):
    return [re.search(r"\[(EB\d+)\]", e).group(1) for e in errors]


class ValidBundleCase(unittest.TestCase):
    def check(self, body):
        return eb.check_bundle(body, "body")

    def test_valid_bundle_with_level_two_headings(self):
        self.assertEqual(self.check(bundle()), [])

    def test_valid_bundle_with_level_three_headings(self):
        self.assertEqual(self.check(bundle(level="###")), [])

    def test_heading_match_is_case_insensitive(self):
        body = bundle().replace("## What changed", "## WHAT CHANGED").replace("## Gates run", "## gates RUN")
        self.assertEqual(self.check(body), [])

    def test_heading_decorations_are_tolerated(self):
        body = bundle().replace("## Intent", "## **Intent:**").replace("## Evidence", "## Evidence ##")
        self.assertEqual(self.check(body), [])

    def test_heading_with_trailing_comment_is_tolerated(self):
        body = bundle().replace("## Intent", "## Intent <!-- required -->")
        self.assertEqual(self.check(body), [])

    def test_heading_qualifiers_are_allowed(self):
        for heading in ("Gates run (local, all exit 0)", "Gates run: all green", "Gates run - local", "Gates run \u2014 local"):
            body = bundle().replace("## Gates run", "## " + heading)
            self.assertEqual(self.check(body), [], heading)

    def test_heading_with_unclosed_qualifier_is_allowed(self):
        body = bundle().replace("## Evidence", "## Evidence (CPU run, 40 samples,")
        self.assertEqual(self.check(body), [])

    def test_crlf_line_endings(self):
        self.assertEqual(self.check(bundle().replace("\n", "\r\n")), [])

    def test_sections_in_any_order_and_mixed_levels(self):
        body = "\n".join(
            [("###" if i % 2 else "##") + f" {name}\n{FILLED[name]}\n" for i, name in enumerate(reversed(eb.SECTIONS))]
        )
        self.assertEqual(self.check(body), [])

    def test_comment_next_to_real_text_counts_as_filled(self):
        body = bundle({"Intent": "<!-- guidance -->\nReal sentence about intent."})
        self.assertEqual(self.check(body), [])

    def test_code_block_only_section_counts_as_filled(self):
        body = bundle({"Evidence": f"{TICKS}text\nOK (10 tests)\n{TICKS}"})
        self.assertEqual(self.check(body), [])

    def test_none_with_reason_is_accepted(self):
        self.assertEqual(self.check(bundle({"Not verified": "None: every path is covered by tests."})), [])

    def test_subheading_inside_section_does_not_end_it(self):
        body = bundle({"Evidence": "#### Run 1\nOutput: OK"})
        self.assertEqual(self.check(body), [])

    def test_adjacent_sections_do_not_swallow_each_other(self):
        body = bundle().replace("## Intent\n" + FILLED["Intent"], "## Intent")
        errors = self.check(body)
        self.assertEqual(codes(errors), ["EB002"])
        self.assertIn("'Intent'", errors[0])


class MissingSectionCase(unittest.TestCase):
    def check(self, body):
        return eb.check_bundle(body, "body")

    def test_single_missing_section_is_named(self):
        errors = self.check(bundle(skip=("Evidence",)))
        self.assertEqual(codes(errors), ["EB001"])
        self.assertIn("'Evidence'", errors[0])

    def test_multiple_missing_sections_are_all_named(self):
        errors = self.check(bundle(skip=("Intent", "Risk tier", "Not verified")))
        self.assertEqual(codes(errors), ["EB001"] * 3)
        for name in ("Intent", "Risk tier", "Not verified"):
            self.assertTrue(any(f"'{name}'" in e for e in errors), name)

    def test_body_without_any_headings_names_all_six(self):
        errors = self.check("Just a free-form description with no headings.")
        self.assertEqual(codes(errors), ["EB001"] * 6)
        for name in eb.SECTIONS:
            self.assertTrue(any(f"'{name}'" in e for e in errors), name)

    def test_empty_and_whitespace_bodies_name_all_six(self):
        for body in ("", "   \n\n\t\n"):
            self.assertEqual(codes(self.check(body)), ["EB001"] * 6)

    def test_unsupported_heading_level_is_reported_with_a_hint(self):
        errors = self.check(bundle().replace("## Intent", "#### Intent"))
        self.assertEqual(codes(errors), ["EB001"])
        self.assertIn("level-4", errors[0])

    def test_level_one_heading_is_not_accepted(self):
        errors = self.check(bundle().replace("## Gates run", "# Gates run"))
        self.assertEqual(codes(errors), ["EB001"])

    def test_similar_heading_text_does_not_match(self):
        errors = self.check(bundle().replace("## Evidence", "## Evidence of nothing"))
        self.assertEqual(codes(errors), ["EB001"])

    def test_hyphenated_extension_does_not_match(self):
        errors = self.check(bundle().replace("## Evidence", "## Evidence-based notes"))
        self.assertEqual(codes(errors), ["EB001"])

    def test_bold_text_is_not_a_heading(self):
        errors = self.check(bundle().replace("## Intent", "**Intent**"))
        self.assertEqual(codes(errors), ["EB001"])

    def test_plain_text_names_are_not_headings(self):
        errors = self.check("Intent\nWhat changed\n")
        self.assertEqual(codes(errors), ["EB001"] * 6)


class EmptyAndPlaceholderCase(unittest.TestCase):
    def check(self, body):
        return eb.check_bundle(body, "body")

    def test_empty_section_is_reported(self):
        errors = self.check(bundle({"Gates run": ""}))
        self.assertEqual(codes(errors), ["EB002"])
        self.assertIn("'Gates run'", errors[0])

    def test_whitespace_only_section_is_reported(self):
        errors = self.check(bundle({"What changed": "   \n\t\n  "}))
        self.assertEqual(codes(errors), ["EB002"])

    def test_html_comment_only_section_is_a_placeholder(self):
        errors = self.check(bundle({"Evidence": "<!-- Test output, plot or screenshot. -->"}))
        self.assertEqual(codes(errors), ["EB003"])

    def test_multiline_html_comment_only_section_is_a_placeholder(self):
        errors = self.check(bundle({"Intent": "<!--\nOne sentence about intent.\n\n## Not verified\n-->"}))
        self.assertEqual(codes(errors), ["EB003"])

    def test_heading_inside_html_comment_is_ignored(self):
        body = bundle(skip=("Not verified",)) + "\n<!--\n## Not verified\nhidden\n-->\n"
        errors = self.check(body)
        self.assertEqual(codes(errors), ["EB001"])

    def test_every_template_comment_is_flagged(self):
        template = (REPO / "adapters" / "template" / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        errors = self.check(template)
        self.assertEqual(codes(errors), ["EB003"] * 6)

    def test_guidance_text_pasted_unedited_is_a_placeholder(self):
        for name in eb.SECTIONS:
            errors = self.check(bundle({name: eb.GUIDANCE[name]}))
            self.assertIn("EB003", codes(errors), name)

    def test_bare_placeholders_are_flagged(self):
        for text in ("TODO", "tbd", "...", "<describe the change>", "_No response_", "[fill in]"):
            errors = self.check(bundle({"Intent": text}))
            self.assertEqual(codes(errors), ["EB003"], text)

    def test_placeholder_word_inside_a_sentence_is_fine(self):
        self.assertEqual(self.check(bundle({"Intent": "Remove the TODO markers from the docs."})), [])

    def test_errors_carry_line_numbers_for_present_sections(self):
        errors = self.check(bundle({"Evidence": ""}))
        self.assertRegex(errors[0], r"^body:\d+: \[EB002\]")


class FencedCodeCase(unittest.TestCase):
    def check(self, body):
        return eb.check_bundle(body, "body")

    def test_headings_inside_fenced_block_do_not_count(self):
        body = bundle(skip=("Risk tier",)) + f"\n{TICKS}markdown\n## Risk tier\nalways-human\n{TICKS}\n"
        errors = self.check(body)
        self.assertEqual(codes(errors), ["EB001"])
        self.assertIn("'Risk tier'", errors[0])

    def test_tilde_fences_are_respected(self):
        body = bundle(skip=("Intent",)) + "\n~~~\n## Intent\ntext\n~~~\n"
        self.assertEqual(codes(self.check(body)), ["EB001"])

    def test_longer_fence_is_not_closed_by_a_shorter_one(self):
        body = bundle(skip=("Intent",)) + f"\n{TICKS}{TICK}\n{TICKS}\n## Intent\ntext\n{TICKS}{TICK}\n"
        self.assertEqual(codes(self.check(body)), ["EB001"])

    def test_pasted_template_inside_a_fence_does_not_satisfy_the_gate(self):
        template = (REPO / "review" / "evidence-bundle.md").read_text(encoding="utf-8")
        self.assertEqual(codes(self.check(template)), ["EB001"] * 6)

    def test_heading_inside_a_fence_does_not_end_a_section(self):
        body = bundle({"Evidence": f"{TICKS}\n## Not a heading\n{TICKS}\nreal output"})
        self.assertEqual(self.check(body), [])

    def test_unclosed_fence_swallows_the_rest(self):
        body = bundle(skip=("Not verified",)) + f"\n{TICKS}\n## Not verified\nlooks real\n"
        self.assertEqual(codes(self.check(body)), ["EB001"])


class RiskTierCase(unittest.TestCase):
    def check(self, body):
        return eb.check_bundle(body, "body")

    def test_each_valid_tier_is_accepted(self):
        for text in ("low: docs only", "Medium, new examples", "HIGH - solver change", "always-human (CI/gate)", "Always human: workflow change"):
            self.assertEqual(self.check(bundle({"Risk tier": text})), [], text)

    def test_missing_tier_is_reported(self):
        errors = self.check(bundle({"Risk tier": "Probably fine, small change."}))
        self.assertEqual(codes(errors), ["EB004"])
        self.assertIn("always-human", errors[0])

    def test_unknown_tier_name_is_reported(self):
        errors = self.check(bundle({"Risk tier": "critical: touches everything"}))
        self.assertEqual(codes(errors), ["EB004"])

    def test_tier_words_inside_other_words_do_not_count(self):
        errors = self.check(bundle({"Risk tier": "Highlights: lowercase notes, mediumship."}))
        self.assertEqual(codes(errors), ["EB004"])

    def test_listing_every_tier_is_reported(self):
        errors = self.check(bundle({"Risk tier": "One of low / medium / high / always-human, to be decided."}))
        self.assertEqual(codes(errors), ["EB005"])

    def test_choice_with_a_reason_that_mentions_another_tier_is_accepted(self):
        text = "always-human: CI configuration. Not high, because no solver code changed."
        self.assertEqual(self.check(bundle({"Risk tier": text})), [])

    def test_tier_in_another_section_does_not_count(self):
        body = bundle({"Risk tier": "See above.", "Intent": "A low-risk docs change."})
        self.assertEqual(codes(self.check(body)), ["EB004"])


class CliCase(unittest.TestCase):
    def run_cli(self, *args, stdin=None, env=None):
        full_env = {k: v for k, v in os.environ.items() if k != "PR_BODY"}
        full_env.update(env or {})
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            input=stdin, capture_output=True, text=True, env=full_env, timeout=60,
        )

    def test_file_flag_passes_on_valid_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "body.md"
            path.write_text(bundle(), encoding="utf-8")
            result = self.run_cli("--file", str(path))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("OK", result.stdout)

    def test_file_flag_fails_and_names_missing_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "body.md"
            path.write_text(bundle(skip=("Gates run", "Evidence")), encoding="utf-8")
            result = self.run_cli("--file", str(path))
        self.assertEqual(result.returncode, 1)
        self.assertIn("[EB001] missing required section 'Gates run'", result.stdout)
        self.assertIn("[EB001] missing required section 'Evidence'", result.stdout)
        self.assertIn("FAILED with 2 error(s)", result.stdout)

    def test_stdin_flag(self):
        self.assertEqual(self.run_cli("--stdin", stdin=bundle()).returncode, 0)
        failing = self.run_cli("--stdin", stdin="no sections here")
        self.assertEqual(failing.returncode, 1)
        self.assertEqual(failing.stdout.count("[EB001]"), 6)
        self.assertIn("stdin:", failing.stdout)

    def test_env_flag(self):
        ok = self.run_cli("--env", "PR_BODY", env={"PR_BODY": bundle()})
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = self.run_cli("--env", "PR_BODY", env={"PR_BODY": bundle({"Intent": ""})})
        self.assertEqual(bad.returncode, 1)
        self.assertIn("env:PR_BODY", bad.stdout)
        self.assertIn("[EB002]", bad.stdout)

    def test_env_flag_with_empty_value_fails_with_all_sections_missing(self):
        result = self.run_cli("--env", "PR_BODY", env={"PR_BODY": ""})
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count("[EB001]"), 6)

    def test_env_flag_with_shell_metacharacters_is_inert(self):
        nasty = "Safe text: $(echo pwned) " + TICK + "echo pwned" + TICK + " ; echo pwned"
        result = self.run_cli("--env", "PR_BODY", env={"PR_BODY": bundle({"Intent": nasty})})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("pwned\n", result.stdout)

    def test_unset_env_variable_is_a_usage_error(self):
        result = self.run_cli("--env", "EB_TEST_VARIABLE_THAT_IS_NOT_SET")
        self.assertEqual(result.returncode, 2)
        self.assertIn("is not set", result.stderr)

    def test_missing_file_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli("--file", str(Path(tmp) / "does-not-exist.md"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read", result.stderr)

    def test_exactly_one_source_is_required(self):
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(self.run_cli("--stdin", "--env", "PR_BODY").returncode, 2)

    def test_main_returns_usage_exit_code_in_process(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(eb.main(["--env", "EB_TEST_VARIABLE_THAT_IS_NOT_SET"]), 2)


class WorkflowCase(unittest.TestCase):
    """Static checks that pin the security properties of the reusable workflow."""

    @classmethod
    def setUpClass(cls):
        cls.text = WORKFLOW.read_text(encoding="utf-8")
        cls.run_blocks = []
        lines = cls.text.split("\n")
        for i, line in enumerate(lines):
            m = re.match(r"^(\s*)(?:- )?run:\s*(.*)$", line)
            if not m:
                continue
            block = [m.group(2)]
            indent = len(m.group(1))
            for nxt in lines[i + 1:]:
                if nxt.strip() and len(nxt) - len(nxt.lstrip()) <= indent:
                    break
                block.append(nxt)
            cls.run_blocks.append("\n".join(block))

    def test_triggers(self):
        self.assertRegex(self.text, r"(?m)^on:\s*$")
        self.assertRegex(self.text, r"(?m)^  workflow_call:")
        self.assertRegex(self.text, r"(?m)^  pull_request:")
        self.assertRegex(self.text, r"types:\s*\[opened, edited, synchronize, reopened\]")

    def test_permissions_are_read_only(self):
        self.assertRegex(self.text, r"(?m)^permissions:\s*\n  contents: read\s*$")
        self.assertNotRegex(self.text, r"(?m)^\s+[\w-]+: write")

    def test_checkout_is_pinned_to_a_commit_sha(self):
        uses = re.findall(r"uses:\s*(\S+)", self.text)
        self.assertTrue(uses)
        for ref in uses:
            self.assertRegex(ref, r"^[\w./-]+@[0-9a-f]{40}$", ref)

    def test_checkout_does_not_persist_credentials(self):
        self.assertIn("persist-credentials: false", self.text)

    def test_job_has_a_five_minute_timeout(self):
        self.assertRegex(self.text, r"timeout-minutes: 5\b")

    def test_pr_body_is_passed_through_env_only(self):
        self.assertRegex(self.text, r"PR_BODY: \$\{\{ github\.event\.pull_request\.body \}\}")
        self.assertTrue(self.run_blocks)
        expression_start = "$" + "{{"
        for block in self.run_blocks:
            self.assertNotIn(expression_start, block, "expressions must not be interpolated into run scripts")
            self.assertIn("check_evidence_bundle.py --env PR_BODY", block)

    def test_pr_body_expression_appears_exactly_once(self):
        self.assertEqual(self.text.count("github.event.pull_request.body"), 1)

    def test_workflow_call_inputs_are_declared(self):
        self.assertRegex(self.text, r"(?m)^      core-ref:")
        self.assertRegex(self.text, r"(?m)^      core-repository:")


if __name__ == "__main__":
    unittest.main()
