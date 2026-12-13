"""Tests for scripts/check_shadow_review.py and the shadow-review workflow (standard library only).

Only generic example text is used. Fixtures are built in memory, in a temporary
directory or against a local HTTP server that stands in for the GitHub API.
"""

import contextlib
import http.server
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_shadow_review.py"
WORKFLOW = REPO / ".github" / "workflows" / "shadow-review.yml"
CHECKLIST = REPO / "review" / "checklist.md"

sys.path.insert(0, str(REPO / "scripts"))
import check_shadow_review as sr  # noqa: E402  (path set up above)

TICK = chr(96)
TICKS = TICK * 3

FIELDS = {
    "Risk tier": "always-human: the diff adds a CI workflow.",
    "Always-human triggers": "CI workflows (new reusable workflow).",
    "Verdict": "APPROVE (shadow). Human sign-off is required; the reviewer never merges.",
    "Findings": "1. scripts/example.py: none blocking.",
    "Suggested gate": "A path-based check for workflow edits.",
}


def review(overrides=None, style="bold", skip=(), heading="## Shadow review (reviewer pass, shadow mode)", extra=""):
    """Build one shadow review comment body in one of the accepted field styles."""
    values = dict(FIELDS)
    values.update(overrides or {})
    lines = [heading, "", "Reviewed the plan, the diff and the evidence.", ""]
    for name, value in values.items():
        if name in skip:
            continue
        if style == "bold":
            lines += [f"**{name}:** {value}", ""]
        elif style == "bullet":
            lines += [f"- **{name}:** {value}"]
        elif style == "colon-outside":
            lines += [f"**{name}**: {value}", ""]
        elif style == "plain":
            lines += [f"{name}: {value}", ""]
        elif style == "heading":
            lines += [f"### {name}", value, ""]
        else:
            raise ValueError(style)
    return "\n".join(lines) + "\n" + extra


def comment(body, assoc="OWNER", created="2026-12-13T10:00:00Z", cid=1):
    return {
        "id": cid,
        "body": body,
        "author_association": assoc,
        "created_at": created,
        "html_url": f"https://example.com/pr/1#issuecomment-{cid}",
    }


def codes(errors):
    return [re.search(r"\[(SR\d+)\]", e).group(1) for e in errors]


def check(comments, **kwargs):
    return sr.check_comments(comments, "pr", **kwargs)


class ValidReviewCase(unittest.TestCase):
    def test_every_field_style_is_accepted(self):
        for style in ("bold", "bullet", "colon-outside", "plain", "heading"):
            with self.subTest(style=style):
                errors, info = check([comment(review(style=style))])
                self.assertEqual(errors, [])
                self.assertEqual(info["tier"], "always-human")
                self.assertEqual(info["verdict"], sr.APPROVE)

    def test_suggested_gate_is_optional(self):
        self.assertEqual(check([comment(review(skip=("Suggested gate",)))])[0], [])

    def test_each_valid_tier_with_matching_triggers(self):
        for tier in ("low", "medium", "high"):
            body = review({"Risk tier": f"{tier}: docs only.", "Always-human triggers": "none."})
            with self.subTest(tier=tier):
                errors, info = check([comment(body)])
                self.assertEqual(errors, [])
                self.assertEqual(info["tier"], tier)

    def test_tier_formatting_variants(self):
        for text in ("**Low**, docs only", TICK + "low" + TICK + " - docs only", "Low (docs only)", "LOW: docs"):
            body = review({"Risk tier": text, "Always-human triggers": "None"})
            with self.subTest(text=text):
                self.assertEqual(check([comment(body)])[0], [])
        for text in ("always-human", "Always human: CI", TICK + "always-human" + TICK + "."):
            with self.subTest(text=text):
                self.assertEqual(check([comment(review({"Risk tier": text}))])[0], [])

    def test_follow_up_heading_and_levels_and_qualifiers(self):
        for heading in (
            "## Follow-up shadow review (reviewer agent, shadow mode)",
            "# Shadow review",
            "### Shadow review: second pass",
            "## Re-shadow review - after fixes",
            "## shadow review",
            "## **Shadow review**",
            "## Shadow review ##",
        ):
            with self.subTest(heading=heading):
                self.assertEqual(check([comment(review(heading=heading))])[0], [])

    def test_findings_may_be_none(self):
        self.assertEqual(check([comment(review({"Findings": "none"}))])[0], [])

    def test_findings_block_spans_a_list_and_nested_items(self):
        body = review(skip=("Findings", "Suggested gate"), extra="**Findings:**\n- first\n  - nested\n- second\n\n**Suggested gate:** none\n")
        review_parsed = sr.parse_review(body)
        self.assertIn("nested", review_parsed["fields"]["Findings"][1])
        self.assertNotIn("Suggested gate", review_parsed["fields"]["Findings"][1])
        self.assertEqual(check([comment(body)])[0], [])

    def test_field_ends_at_the_next_heading(self):
        body = review(extra="\n### Checklist\n1. Intent: pass.\n")
        parsed = sr.parse_review(body)
        self.assertNotIn("Checklist", parsed["fields"]["Suggested gate"][1])

    def test_heading_findings_with_qualifier(self):
        body = review(skip=("Findings",), extra="\n### Findings (none blocking)\n1. a note\n\n### Suggested follow-ups (not in this PR)\n- later\n")
        parsed = sr.parse_review(body)
        self.assertIn("a note", parsed["fields"]["Findings"][1])
        self.assertNotIn("later", parsed["fields"]["Findings"][1])
        self.assertEqual(check([comment(body)])[0], [])

    def test_findings_heading_with_trailing_words(self):
        body = review(skip=("Findings",), extra="\n### Findings from the previous review\n1. fixed.\n")
        self.assertEqual(check([comment(body)])[0], [])

    def test_preamble_before_the_marker_is_ignored(self):
        body = "**Verdict:** CHANGES REQUESTED (shadow)\n\n" + review()
        errors, info = check([comment(body)])
        self.assertEqual(errors, [])
        self.assertEqual(info["verdict"], sr.APPROVE)

    def test_crlf_line_endings(self):
        self.assertEqual(check([comment(review().replace("\n", "\r\n"))])[0], [])

    def test_success_summary_names_the_comment(self):
        _, info = check([comment(review(), cid=42)])
        self.assertIn("issuecomment-42", info["url"])


class MissingReviewCase(unittest.TestCase):
    def test_no_comments(self):
        errors, info = check([])
        self.assertEqual(codes(errors), ["SR001"])
        self.assertEqual(info["candidates"], 0)

    def test_normal_comments_are_not_shadow_reviews(self):
        comments = [
            comment("Looks good to me, thanks!", cid=1),
            comment("Risk tier: low\nVerdict: APPROVE (shadow)\nFindings: none\nAlways-human triggers: none", cid=2),
            comment("", cid=3),
            {"id": 4, "body": None, "author_association": "OWNER"},
        ]
        self.assertEqual(codes(check(comments)[0]), ["SR001"])

    def test_similar_headings_are_not_markers(self):
        for heading in ("## Shadow review requested", "## Shadow reviewer notes", "## My shadow review", "#### Shadow review", "Shadow review"):
            with self.subTest(heading=heading):
                self.assertEqual(codes(check([comment(review(heading=heading))])[0]), ["SR001"])

    def test_marker_in_a_code_fence_or_html_comment_or_quote_does_not_count(self):
        fenced = TICKS + "markdown\n" + review() + TICKS + "\n"
        commented = "<!--\n" + review() + "\n-->\n"
        quoted = "\n".join("> " + line for line in review().split("\n"))
        for body in (fenced, commented, quoted):
            with self.subTest(body=body[:20]):
                self.assertEqual(codes(check([comment(body)])[0]), ["SR001"])

    def test_untrusted_authors_are_ignored_and_reported(self):
        for assoc in ("NONE", "CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "", None):
            with self.subTest(assoc=assoc):
                errors, _ = check([comment(review(), assoc=assoc)])
                self.assertEqual(codes(errors), ["SR001"])
        errors, _ = check([comment(review(), assoc="NONE")])
        self.assertIn("1 shadow review comment(s) from authors outside", errors[0])

    def test_trusted_associations_are_configurable_and_case_insensitive(self):
        self.assertEqual(check([comment(review(), assoc="owner")])[0], [])
        self.assertEqual(check([comment(review(), assoc="CONTRIBUTOR")], trusted=["contributor"])[0], [])
        self.assertEqual(codes(check([comment(review(), assoc="OWNER")], trusted=["MEMBER"])[0]), ["SR001"])

    def test_unedited_template_is_an_incomplete_review_not_a_missing_one(self):
        errors, _ = check([comment(template_block())])
        self.assertEqual(sorted(set(codes(errors))), ["SR003"])
        self.assertEqual(len(errors), 4)


def template_block():
    """The shadow review template from review/checklist.md, section 7."""
    text = CHECKLIST.read_text(encoding="utf-8")
    m = re.search(TICKS + r"markdown\n(## Shadow review.*?)\n" + TICKS, text, re.DOTALL)
    assert m, "template block not found in review/checklist.md"
    return m.group(1)


class IncompleteReviewCase(unittest.TestCase):
    def test_each_required_field_missing_is_named(self):
        for name in sr.REQUIRED_FIELDS:
            with self.subTest(field=name):
                errors, _ = check([comment(review(skip=(name,)))])
                self.assertIn("SR002", codes(errors))
                self.assertIn(f"missing required field '{name}'", " ".join(errors))

    def test_all_required_fields_missing(self):
        errors, _ = check([comment("## Shadow review\n\nLooks fine to me.\n")])
        self.assertEqual(codes(errors), ["SR002"] * 4)

    def test_empty_fields(self):
        for name in sr.REQUIRED_FIELDS:
            for style in ("bold", "heading"):
                with self.subTest(field=name, style=style):
                    errors, _ = check([comment(review({name: ""}, style=style))])
                    self.assertIn("SR003", codes(errors))

    def test_placeholder_fields(self):
        for value in ("TODO", "tbd", "...", "<findings>", "[fill in]", "<none, or which ones> and more", "-"):
            with self.subTest(value=value):
                errors, _ = check([comment(review({"Findings": value}))])
                self.assertEqual(codes(errors), ["SR003"])

    def test_html_comment_only_field_is_empty(self):
        errors, _ = check([comment(review({"Findings": "<!-- fill in -->"}))])
        self.assertEqual(codes(errors), ["SR003"])

    def test_placeholder_word_inside_a_sentence_is_fine(self):
        self.assertEqual(check([comment(review({"Findings": "No TODO markers were left behind."}))])[0], [])

    def test_errors_carry_line_numbers(self):
        errors, _ = check([comment(review({"Findings": ""}))])
        self.assertRegex(errors[0], r":\d+: \[SR003\]")

    def test_field_in_a_code_fence_does_not_count(self):
        body = review(skip=("Verdict",)) + TICKS + "\n**Verdict:** APPROVE (shadow)\n" + TICKS + "\n"
        self.assertEqual(codes(check([comment(body)])[0]), ["SR002"])

    def test_field_in_an_html_comment_does_not_count(self):
        body = review(skip=("Verdict",)) + "<!--\n**Verdict:** APPROVE (shadow)\n-->\n"
        self.assertEqual(codes(check([comment(body)])[0]), ["SR002"])

    def test_field_in_a_quote_does_not_count(self):
        body = review(skip=("Verdict",)) + "> **Verdict:** APPROVE (shadow)\n"
        self.assertEqual(codes(check([comment(body)])[0]), ["SR002"])

    def test_first_occurrence_of_a_field_wins(self):
        body = review({"Verdict": "CHANGES REQUESTED (shadow)"}) + "\n**Verdict:** APPROVE (shadow)\n"
        self.assertEqual(codes(check([comment(body)])[0]), ["SR008"])


class TierCase(unittest.TestCase):
    def tier(self, text, triggers="none"):
        return check([comment(review({"Risk tier": text, "Always-human triggers": triggers}))])[0]

    def test_unknown_tier_is_reported(self):
        for text in ("critical: bad", "Not sure yet", "This is low risk", "lowest", "high-risk", "medium-high"):
            with self.subTest(text=text):
                self.assertEqual(codes(self.tier(text)), ["SR004"])

    def test_listing_every_tier_is_reported(self):
        self.assertEqual(codes(self.tier("low / medium / high / always-human, and why")), ["SR005"])
        self.assertEqual(codes(self.tier("low, medium, high, always human")), ["SR005"])

    def test_choice_with_a_reason_that_mentions_another_tier_is_accepted(self):
        self.assertEqual(self.tier("high: not low, because the public API changes", "none"), [])

    def test_always_human_tier_with_no_trigger_is_inconsistent(self):
        for triggers in ("none", "None.", "n/a", "No triggers.", TICK + "none" + TICK):
            with self.subTest(triggers=triggers):
                self.assertEqual(codes(self.tier("always-human: CI", triggers)), ["SR006"])

    def test_lower_tier_with_a_trigger_is_inconsistent(self):
        for tier in ("low", "medium", "high"):
            with self.subTest(tier=tier):
                self.assertEqual(codes(self.tier(f"{tier}: docs", "CI workflow configuration")), ["SR006"])

    def test_none_with_trailing_explanation_is_none(self):
        self.assertEqual(self.tier("low: docs", "None. No release, credential or safety-limit paths."), [])

    def test_inconsistency_is_not_reported_when_the_tier_is_invalid(self):
        self.assertEqual(codes(self.tier("bogus", "CI workflow")), ["SR004"])


class VerdictCase(unittest.TestCase):
    def verdict(self, text):
        return check([comment(review({"Verdict": text}))])

    def test_approving_verdict_variants(self):
        for text in ("APPROVE (shadow)", TICK + "APPROVE (shadow)" + TICK + ", for human decision only", "**APPROVE (shadow)**.", "approve (shadow) - ok"):
            with self.subTest(text=text):
                errors, info = self.verdict(text)
                self.assertEqual(errors, [])
                self.assertEqual(info["verdict"], sr.APPROVE)

    def test_changes_requested_blocks_the_merge(self):
        for text in ("CHANGES REQUESTED (shadow)", TICK + "CHANGES REQUESTED (shadow)" + TICK + ": see findings"):
            with self.subTest(text=text):
                errors, info = self.verdict(text)
                self.assertEqual(codes(errors), ["SR008"])
                self.assertEqual(info["verdict"], sr.CHANGES)

    def test_invalid_verdicts(self):
        for text in ("approved", "APPROVE", "LGTM", "Not an APPROVE (shadow)", "APPROVE (human)", "maybe"):
            with self.subTest(text=text):
                self.assertEqual(codes(self.verdict(text)[0]), ["SR007"])

    def test_listing_both_verdicts_is_ambiguous(self):
        self.assertEqual(codes(self.verdict("APPROVE (shadow) or CHANGES REQUESTED (shadow)")[0]), ["SR007"])
        self.assertEqual(codes(self.verdict("CHANGES REQUESTED (shadow), later APPROVE (shadow)")[0]), ["SR007"])


class NewestReviewDecidesCase(unittest.TestCase):
    def test_follow_up_approval_supersedes_changes_requested(self):
        comments = [
            comment(review({"Verdict": "CHANGES REQUESTED (shadow)"}), created="2026-12-13T10:00:00Z", cid=1),
            comment(review(heading="## Follow-up shadow review"), created="2026-12-13T11:00:00Z", cid=2),
        ]
        errors, info = check(comments)
        self.assertEqual(errors, [])
        self.assertIn("issuecomment-2", info["url"])
        self.assertEqual(info["candidates"], 2)

    def test_later_changes_requested_blocks_an_earlier_approval(self):
        comments = [
            comment(review(), created="2026-12-13T10:00:00Z", cid=1),
            comment(review({"Verdict": "CHANGES REQUESTED (shadow)"}), created="2026-12-13T11:00:00Z", cid=2),
        ]
        self.assertEqual(codes(check(comments)[0]), ["SR008"])

    def test_newest_incomplete_review_fails_even_if_an_older_one_is_valid(self):
        comments = [
            comment(review(), created="2026-12-13T10:00:00Z", cid=1),
            comment(review(skip=("Verdict",)), created="2026-12-13T11:00:00Z", cid=2),
        ]
        self.assertEqual(codes(check(comments)[0]), ["SR002"])

    def test_order_follows_created_at_not_list_position(self):
        comments = [
            comment(review(), created="2026-12-13T11:00:00Z", cid=2),
            comment(review({"Verdict": "CHANGES REQUESTED (shadow)"}), created="2026-12-13T10:00:00Z", cid=1),
        ]
        self.assertEqual(check(comments)[0], [])

    def test_list_order_is_used_without_timestamps(self):
        first = {"body": review(), "author_association": "OWNER"}
        second = {"body": review({"Verdict": "CHANGES REQUESTED (shadow)"}), "author_association": "OWNER"}
        self.assertEqual(codes(check([first, second])[0]), ["SR008"])
        self.assertEqual(check([second, first])[0], [])

    def test_untrusted_comment_cannot_override_a_trusted_review(self):
        comments = [
            comment(review({"Verdict": "CHANGES REQUESTED (shadow)"}), created="2026-12-13T10:00:00Z", cid=1),
            comment(review(), assoc="NONE", created="2026-12-13T12:00:00Z", cid=2),
        ]
        self.assertEqual(codes(check(comments)[0]), ["SR008"])

    def test_untrusted_comment_cannot_block_a_trusted_approval(self):
        comments = [
            comment(review(), created="2026-12-13T10:00:00Z", cid=1),
            comment(review({"Verdict": "CHANGES REQUESTED (shadow)"}), assoc="NONE", created="2026-12-13T12:00:00Z", cid=2),
        ]
        self.assertEqual(check(comments)[0], [])

    def test_unrelated_comments_between_reviews_are_ignored(self):
        comments = [
            comment(review(), created="2026-12-13T10:00:00Z", cid=1),
            comment("Thanks, will merge after the weekend.", created="2026-12-13T12:00:00Z", cid=2),
        ]
        self.assertEqual(check(comments)[0], [])


class HeadShaCase(unittest.TestCase):
    HEAD = "1c16fdf2b3a4c5d6e7f8091a2b3c4d5e6f708192"

    def test_short_and_full_sha_mentions_pass(self):
        for mention in ("diff at " + TICK + "1c16fdf" + TICK, "commit " + self.HEAD):
            with self.subTest(mention=mention):
                body = review({"Findings": f"none, reviewed {mention}"})
                self.assertEqual(check([comment(body)], head_sha=self.HEAD)[0], [])

    def test_missing_or_stale_sha_fails(self):
        for findings in ("none", "none, reviewed 586dbe6", "none, reviewed abc1234 and 1c16fd"):
            with self.subTest(findings=findings):
                errors, _ = check([comment(review({"Findings": findings}))], head_sha=self.HEAD)
                self.assertEqual(codes(errors), ["SR009"])

    def test_sha_is_optional_by_default(self):
        self.assertEqual(check([comment(review())])[0], [])

    def test_sha_in_the_marker_preamble_counts(self):
        body = review(extra="") .replace("Reviewed the plan", "Reviewed 1c16fdf, the plan")
        self.assertEqual(check([comment(body)], head_sha=self.HEAD)[0], [])


class JsonInputCase(unittest.TestCase):
    def test_list_object_and_slurped_pages(self):
        items = [comment(review())]
        self.assertEqual(len(sr.parse_comments_json(json.dumps(items), "x")), 1)
        self.assertEqual(len(sr.parse_comments_json(json.dumps({"comments": items}), "x")), 1)
        self.assertEqual(len(sr.parse_comments_json(json.dumps([items, items]), "x")), 2)

    def test_invalid_json_and_wrong_shapes(self):
        for text in ("not json", "42", '"text"', "{}"):
            with self.subTest(text=text):
                with self.assertRaises(SystemExit):
                    sr.parse_comments_json(text, "x")

    def test_non_dict_items_are_skipped(self):
        self.assertEqual(codes(check(["text", 3, None])[0]), ["SR001"])


class CliCase(unittest.TestCase):
    def run_cli(self, *args, stdin=None, env=None):
        full_env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GITHUB_API_URL")}
        full_env.update(env or {})
        return subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            input=stdin, capture_output=True, text=True, env=full_env, timeout=60,
        )

    def test_comments_file_pass_and_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.json"
            bad = Path(tmp) / "bad.json"
            good.write_text(json.dumps([comment(review())]), encoding="utf-8")
            bad.write_text(json.dumps([comment("Nice work.")]), encoding="utf-8")
            ok = self.run_cli("--comments-file", str(good))
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            self.assertIn("OK (risk tier always-human, verdict APPROVE (shadow)", ok.stdout)
            failing = self.run_cli("--comments-file", str(bad))
            self.assertEqual(failing.returncode, 1)
            self.assertIn("[SR001]", failing.stdout)
            self.assertIn("FAILED with 1 error(s)", failing.stdout)

    def test_comments_from_stdin(self):
        self.assertEqual(self.run_cli("--comments-file", "-", stdin=json.dumps([comment(review())])).returncode, 0)
        empty = self.run_cli("--comments-file", "-", stdin="[]")
        self.assertEqual(empty.returncode, 1)
        self.assertIn("stdin:", empty.stdout)

    def test_body_file_checks_a_draft_before_posting(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "review.md"
            path.write_text(review(), encoding="utf-8")
            self.assertEqual(self.run_cli("--body-file", str(path)).returncode, 0)
            path.write_text(review(skip=("Verdict", "Findings")), encoding="utf-8")
            result = self.run_cli("--body-file", str(path))
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout.count("[SR002]"), 2)

    def test_body_file_from_stdin_with_blocking_verdict(self):
        result = self.run_cli("--body-file", "-", stdin=review({"Verdict": "CHANGES REQUESTED (shadow)"}))
        self.assertEqual(result.returncode, 1)
        self.assertIn("[SR008]", result.stdout)

    def test_unedited_template_fails_from_the_command_line(self):
        result = self.run_cli("--body-file", "-", stdin=template_block())
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count("[SR003]"), 4)

    def test_trusted_associations_flag(self):
        stdin = json.dumps([comment(review(), assoc="CONTRIBUTOR")])
        self.assertEqual(self.run_cli("--comments-file", "-", stdin=stdin).returncode, 1)
        self.assertEqual(self.run_cli("--comments-file", "-", "--trusted-associations", "OWNER,CONTRIBUTOR", stdin=stdin).returncode, 0)

    def test_head_sha_flag(self):
        stdin = json.dumps([comment(review({"Findings": "none, reviewed 1c16fdf"}))])
        self.assertEqual(self.run_cli("--comments-file", "-", "--head-sha", "1c16fdf2b3a4", stdin=stdin).returncode, 0)
        stale = self.run_cli("--comments-file", "-", "--head-sha", "aaaaaaa1111", stdin=stdin)
        self.assertEqual(stale.returncode, 1)
        self.assertIn("[SR009]", stale.stdout)
        self.assertEqual(self.run_cli("--comments-file", "-", "--head-sha", "", stdin=stdin).returncode, 0)

    def test_invalid_head_sha_is_a_usage_error(self):
        result = self.run_cli("--comments-file", "-", "--head-sha", "not-a-sha", stdin="[]")
        self.assertEqual(result.returncode, 2)

    def test_missing_and_malformed_files_are_usage_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = self.run_cli("--comments-file", str(Path(tmp) / "missing.json"))
            self.assertEqual(result.returncode, 2)
            self.assertIn("cannot read", result.stderr)
            broken = Path(tmp) / "broken.json"
            broken.write_text("{not json", encoding="utf-8")
            self.assertEqual(self.run_cli("--comments-file", str(broken)).returncode, 2)
            self.assertEqual(self.run_cli("--body-file", str(Path(tmp) / "missing.md")).returncode, 2)

    def test_exactly_one_mode_is_required(self):
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(self.run_cli("--comments-file", "-", "--body-file", "-").returncode, 2)
        self.assertEqual(self.run_cli("--github", "--body-file", "-").returncode, 2)

    def test_github_mode_validates_its_arguments(self):
        env = {"GITHUB_TOKEN": "t"}
        self.assertEqual(self.run_cli("--github", env=env).returncode, 2)
        self.assertEqual(self.run_cli("--github", "--repo", "owner/name", env=env).returncode, 2)
        self.assertEqual(self.run_cli("--github", "--repo", "bad repo; id", "--pr", "1", env=env).returncode, 2)
        self.assertEqual(self.run_cli("--github", "--repo", "owner/name", "--pr", "1; id", env=env).returncode, 2)
        missing = self.run_cli("--github", "--repo", "owner/name", "--pr", "1")
        self.assertEqual(missing.returncode, 2)
        self.assertIn("GITHUB_TOKEN", missing.stderr)

    def test_main_returns_usage_exit_code_in_process(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sr.main(["--body-file", "/nonexistent/path/review.md"]), 2)


class FakeGitHub(http.server.BaseHTTPRequestHandler):
    """Serves PR comments in pages of 100 and records the requests."""

    comments: list = []
    requests: list = []
    status = 200

    def do_GET(self):  # noqa: N802  (http.server API)
        type(self).requests.append((self.path, self.headers.get("Authorization"), self.headers.get("Accept")))
        if type(self).status != 200:
            self.send_response(type(self).status)
            self.end_headers()
            return
        m = re.search(r"[?&]page=(\d+)", self.path)
        page = int(m.group(1)) if m else 1
        data = type(self).comments[(page - 1) * 100:page * 100]
        payload = json.dumps(data).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *args):  # keep test output quiet
        pass


class GithubModeCase(unittest.TestCase):
    def setUp(self):
        FakeGitHub.comments = []
        FakeGitHub.requests = []
        FakeGitHub.status = 200
        self.server = http.server.HTTPServer(("127.0.0.1", 0), FakeGitHub)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.env = {
            "GITHUB_TOKEN": "secret-token-value",
            "GITHUB_API_URL": f"http://127.0.0.1:{self.server.server_port}",
        }

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def run_cli(self, *args):
        full_env = {k: v for k, v in os.environ.items() if k not in ("GITHUB_TOKEN", "GITHUB_API_URL")}
        full_env.update(self.env)
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--github", "--repo", "owner/name", "--pr", "7", *args],
            capture_output=True, text=True, env=full_env, timeout=60,
        )

    def test_passes_when_the_pr_has_a_valid_review(self):
        FakeGitHub.comments = [comment("hello", cid=1), comment(review(), cid=2)]
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        path, auth, accept = FakeGitHub.requests[0]
        self.assertTrue(path.startswith("/repos/owner/name/issues/7/comments"))
        self.assertEqual(auth, "Bearer secret-token-value")
        self.assertIn("github", accept)

    def test_fails_when_the_pr_has_no_review(self):
        FakeGitHub.comments = [comment("hello", cid=1)]
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("[SR001]", result.stdout)
        self.assertIn("owner/name#7", result.stdout)

    def test_fails_on_a_blocking_review(self):
        FakeGitHub.comments = [comment(review({"Verdict": "CHANGES REQUESTED (shadow)"}), cid=1)]
        self.assertEqual(self.run_cli().returncode, 1)

    def test_all_pages_are_read(self):
        filler = [comment(f"note {i}", cid=i, created=f"2026-12-12T10:{i % 60:02d}:00Z") for i in range(1, 151)]
        FakeGitHub.comments = filler + [comment(review(), cid=151, created="2026-12-13T10:00:00Z")]
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertGreaterEqual(len(FakeGitHub.requests), 2)

    def test_http_errors_are_usage_errors_and_never_print_the_token(self):
        FakeGitHub.status = 404
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertIn("HTTP 404", result.stderr)
        self.assertNotIn("secret-token-value", result.stdout + result.stderr)

    def test_unreachable_api_is_a_usage_error(self):
        self.env["GITHUB_API_URL"] = "http://127.0.0.1:9"
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("secret-token-value", result.stdout + result.stderr)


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

    def test_unsafe_triggers_are_not_used(self):
        self.assertNotRegex(self.text, r"(?m)^  pull_request_target:")
        self.assertNotRegex(self.text, r"(?m)^  issue_comment:")
        self.assertNotRegex(self.text, r"(?m)^  workflow_run:")

    def test_permissions_are_read_only(self):
        self.assertRegex(self.text, r"(?m)^permissions:\s*\n  contents: read\n  pull-requests: read\s*\n")
        self.assertNotRegex(self.text, r"(?m)^\s+[\w-]+: write")

    def test_actions_are_pinned_to_commit_shas(self):
        uses = re.findall(r"uses:\s*(\S+)", self.text)
        self.assertTrue(uses)
        for ref in uses:
            self.assertRegex(ref, r"^[\w./-]+@[0-9a-f]{40}$", ref)

    def test_checkout_matches_the_other_workflows(self):
        ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        pinned = re.search(r"actions/checkout@[0-9a-f]{40}", ci).group(0)
        self.assertIn(pinned, self.text)

    def test_checkout_does_not_persist_credentials(self):
        self.assertIn("persist-credentials: false", self.text)

    def test_job_has_a_five_minute_timeout(self):
        self.assertRegex(self.text, r"timeout-minutes: 5\b")

    def test_job_only_runs_on_pull_requests(self):
        self.assertIn("if: github.event_name == 'pull_request'", self.text)

    def test_no_expression_is_interpolated_into_a_run_script(self):
        self.assertTrue(self.run_blocks)
        expression_start = "$" + "{{"
        for block in self.run_blocks:
            self.assertNotIn(expression_start, block, "expressions must not be interpolated into run scripts")
            self.assertIn("check_shadow_review.py --github", block)

    def test_run_script_quotes_every_variable(self):
        for block in self.run_blocks:
            for var in re.findall(r"\$\{?(\w+)\}?", block):
                self.assertRegex(block, r'"\$' + var + '"', f"{var} must be double quoted")

    def test_no_comment_or_title_text_is_read_from_the_event(self):
        for forbidden in ("comment.body", "pull_request.body", "pull_request.title", "head_ref", "github.event.comment"):
            self.assertNotIn(forbidden, self.text)

    def test_token_is_only_the_job_token(self):
        self.assertIn("GITHUB_TOKEN: $" + "{{ github.token }}", self.text)
        self.assertNotIn("secrets.", self.text)

    def test_workflow_call_inputs_are_declared_without_a_hardcoded_repository(self):
        for name in ("core-ref", "core-repository", "trusted-associations", "require-head-sha"):
            self.assertRegex(self.text, rf"(?m)^      {name}:")
        block = self.text.split("core-repository:", 1)[1].split("trusted-associations:", 1)[0]
        self.assertIn("required: true", block)
        self.assertNotIn("default:", block)
        self.assertNotRegex(self.text, r"(?m)^\s*(?:default|repository):\s*[\w.-]+/[\w.-]+\s*$")

    def test_required_inputs_are_core_ref_and_core_repository(self):
        for name in ("core-ref", "core-repository"):
            self.assertIn("required: true", self.text.split(f"      {name}:", 1)[1].split("type:", 1)[0])


class DocsCase(unittest.TestCase):
    """The documented format and the checker must stay in step."""

    def test_checklist_documents_every_field_and_the_marker(self):
        text = CHECKLIST.read_text(encoding="utf-8")
        for name in sr.REQUIRED_FIELDS + sr.OPTIONAL_FIELDS:
            self.assertIn(name, text)
        for needle in ("## Shadow review", sr.APPROVE, sr.CHANGES, "check_shadow_review.py"):
            self.assertIn(needle, text)

    def test_template_in_the_checklist_is_parsed_into_every_field(self):
        parsed = sr.parse_review(template_block())
        self.assertEqual(set(parsed["fields"]), set(sr.REQUIRED_FIELDS + sr.OPTIONAL_FIELDS))

    def test_filled_template_passes(self):
        body = template_block()
        replacements = {
            "<plan or issue>": "the plan",
            "<commit sha>": "abc1234",
            "<low, medium, high or always-human>, and why": "low, docs only",
            "<none, or which ones>": "none",
            "<APPROVE (shadow) or CHANGES REQUESTED (shadow)>": "APPROVE (shadow)",
            "<one line per section 1 to 6: pass, or what failed>": "all pass",
            "<concrete, file-referenced findings, or none>": "none",
            "<deterministic check that would catch a repeat, or none>": "none",
        }
        for old, new in replacements.items():
            body = body.replace(old, new)
        self.assertNotIn("<", body)
        self.assertEqual(check([comment(body)])[0], [])

    def test_adapter_template_documents_the_gate(self):
        text = (REPO / "adapters" / "template" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("## PR shadow review gate", text)
        for code in ("SR001", "SR002", "SR003", "SR004", "SR005", "SR006", "SR007", "SR008", "SR009"):
            self.assertIn(code, text)
        self.assertIn("shadow-review.yml@<core-sha>", text)
        self.assertIn("pull-requests: read", text)

    def test_every_error_code_is_emitted_by_the_script(self):
        source = SCRIPT.read_text(encoding="utf-8")
        for n in range(1, 10):
            self.assertIn(f"SR00{n}", source)


if __name__ == "__main__":
    unittest.main()
