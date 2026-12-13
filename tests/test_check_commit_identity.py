"""Tests for scripts/check_commit_identity.sh (standard library only).

Each test builds a throwaway git repository in a temporary directory, creates
commits with chosen author and committer identities, and runs the gate on it.
Only generic example emails are used.
"""

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_commit_identity.sh"

GOOD = "dev@example.com"
GOOD_ALT = "Dev.Alt@Example.com"
BAD = "disallowed@corp.example"


def git_env(home):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "ALLOWED_COMMIT_EMAILS"))}
    env.update(
        HOME=home,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
    )
    return env


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git and bash are required")
class IdentityGateCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.env = git_env(str(self.tmp))
        self.git("init", "-q", "-b", "main")
        self.counter = 0

    def git(self, *args, env_extra=None):
        env = dict(self.env)
        if env_extra:
            env.update(env_extra)
        proc = subprocess.run(
            ["git", *args], cwd=self.repo, env=env, capture_output=True, text=True
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return proc.stdout.strip()

    def commit(self, author=GOOD, committer=None):
        committer = committer or author
        self.counter += 1
        (self.repo / f"file{self.counter}.txt").write_text(f"{self.counter}\n")
        self.git("add", ".")
        self.git(
            "commit", "-q", "-m", f"commit {self.counter}",
            env_extra={
                "GIT_AUTHOR_NAME": "Dev", "GIT_AUTHOR_EMAIL": author,
                "GIT_COMMITTER_NAME": "Dev", "GIT_COMMITTER_EMAIL": committer,
            },
        )
        return self.git("rev-parse", "HEAD")

    def gate(self, *args, env_extra=None):
        env = dict(self.env)
        if env_extra:
            env.update(env_extra)
        proc = subprocess.run(
            ["bash", str(SCRIPT), "--repo", str(self.repo), *args],
            env=env, capture_output=True, text=True,
        )
        return proc.returncode, proc.stdout + proc.stderr


class TestPass(IdentityGateCase):
    def test_compliant_author_and_committer_passes(self):
        self.commit(GOOD)
        code, out = self.gate("--allowed", GOOD)
        self.assertEqual(code, 0, out)
        self.assertIn("OK (1 commit(s)", out)

    def test_matching_is_case_insensitive_both_ways(self):
        self.commit(GOOD_ALT)
        code, out = self.gate("--allowed", "dev.alt@example.com")
        self.assertEqual(code, 0, out)
        code, out = self.gate("--allowed", "DEV.ALT@EXAMPLE.COM, other@example.com")
        self.assertEqual(code, 0, out)

    def test_allowlist_from_environment(self):
        self.commit(GOOD)
        code, out = self.gate(env_extra={"ALLOWED_COMMIT_EMAILS": f"x@example.com {GOOD}"})
        self.assertEqual(code, 0, out)

    def test_allowed_flag_takes_precedence_over_environment(self):
        self.commit(GOOD)
        code, out = self.gate("--allowed", GOOD, env_extra={"ALLOWED_COMMIT_EMAILS": BAD})
        self.assertEqual(code, 0, out)


class TestFail(IdentityGateCase):
    def test_disallowed_author_fails_with_clear_output(self):
        sha = self.commit(author=BAD, committer=GOOD)
        code, out = self.gate("--allowed", GOOD)
        self.assertEqual(code, 1, out)
        self.assertIn(sha, out)
        self.assertIn("author", out)
        self.assertIn(BAD, out)
        self.assertNotIn("committer email", out)

    def test_disallowed_committer_fails_even_when_author_allowed(self):
        sha = self.commit(author=GOOD, committer=BAD)
        code, out = self.gate("--allowed", GOOD)
        self.assertEqual(code, 1, out)
        self.assertIn(f"FAIL {sha} committer email '{BAD}'", out)
        self.assertNotIn("author email", out)

    def test_bad_commit_buried_in_range_is_caught(self):
        base = self.commit(GOOD)
        self.commit(GOOD)
        bad = self.commit(author=GOOD, committer=BAD)
        self.commit(GOOD)
        head = self.git("rev-parse", "HEAD")
        code, out = self.gate("--allowed", GOOD, "--range", f"{base}..{head}")
        self.assertEqual(code, 1, out)
        self.assertIn(bad, out)
        self.assertIn("3 commit(s)", out)

    def test_range_excludes_commits_before_base(self):
        self.commit(BAD)
        base = self.git("rev-parse", "HEAD")
        self.commit(GOOD)
        code, out = self.gate("--allowed", GOOD, "--range", f"{base}..HEAD")
        self.assertEqual(code, 0, out)
        code, out = self.gate("--allowed", GOOD)
        self.assertEqual(code, 1, out)

    def test_bad_range_is_a_configuration_error(self):
        self.commit(GOOD)
        code, out = self.gate("--allowed", GOOD, "--range", "no-such-ref..HEAD")
        self.assertEqual(code, 2, out)
        self.assertIn("cannot read commit range", out)


class TestConfigFile(IdentityGateCase):
    def write_agents(self, body):
        path = self.tmp / "AGENTS.md"
        path.write_text(body)
        return str(path)

    def test_reads_allowed_commit_emails_from_agents_md(self):
        self.commit(GOOD)
        cfg = self.write_agents(
            "# AGENTS.md\n\n## Commit identity\n\n" + chr(96) * 3 + "text\n"
            f"allowed_commit_emails: {GOOD}, other@example.com\n" + chr(96) * 3 + "\n"
        )
        code, out = self.gate("--config", cfg)
        self.assertEqual(code, 0, out)

    def test_reads_bulleted_and_backticked_field(self):
        self.commit(GOOD)
        tick = chr(96)
        cfg = self.write_agents(f"- {tick}allowed_commit_emails{tick}: {tick}{GOOD}{tick}\n")
        code, out = self.gate("--config", cfg)
        self.assertEqual(code, 0, out)

    def test_config_allowlist_rejects_other_identity(self):
        self.commit(author=GOOD, committer=BAD)
        cfg = self.write_agents(f"allowed_commit_emails: {GOOD}\n")
        code, out = self.gate("--config", cfg)
        self.assertEqual(code, 1, out)
        self.assertIn(BAD, out)

    def test_config_without_field_fails_safely(self):
        self.commit(GOOD)
        cfg = self.write_agents("# AGENTS.md\n\nNothing configured here.\n")
        code, out = self.gate("--config", cfg)
        self.assertEqual(code, 2, out)
        self.assertIn("no allowed_commit_emails field", out)

    def test_missing_config_file_fails_safely(self):
        self.commit(GOOD)
        code, out = self.gate("--config", str(self.tmp / "missing.md"))
        self.assertEqual(code, 2, out)

    def test_template_placeholder_is_rejected(self):
        self.commit(GOOD)
        template = REPO / "adapters" / "template" / "AGENTS.md"
        code, out = self.gate("--config", str(template))
        self.assertEqual(code, 2, out)
        self.assertIn("not a valid email", out)


class TestMissingAllowlist(IdentityGateCase):
    def test_no_allowlist_source_fails_safely(self):
        self.commit(GOOD)
        code, out = self.gate()
        self.assertEqual(code, 2, out)
        self.assertIn("no allowlist configured", out)

    def test_empty_allowed_flag_fails_safely(self):
        self.commit(GOOD)
        for value in ("", "  ", ",,"):
            code, out = self.gate("--allowed", value)
            self.assertEqual(code, 2, out)
            self.assertIn("empty", out)

    def test_empty_environment_value_fails_safely(self):
        self.commit(GOOD)
        code, out = self.gate(env_extra={"ALLOWED_COMMIT_EMAILS": ""})
        self.assertEqual(code, 2, out)

    def test_empty_config_value_fails_safely(self):
        self.commit(GOOD)
        cfg = self.tmp / "AGENTS.md"
        cfg.write_text("allowed_commit_emails:\n")
        code, out = self.gate("--config", str(cfg))
        self.assertEqual(code, 2, out)
        self.assertIn("empty", out)

    def test_invalid_entry_fails_safely(self):
        self.commit(GOOD)
        code, out = self.gate("--allowed", "not-an-email")
        self.assertEqual(code, 2, out)
        self.assertIn("not a valid email", out)

    def test_unknown_argument_fails(self):
        code, out = self.gate("--bogus")
        self.assertEqual(code, 2, out)


if __name__ == "__main__":
    unittest.main()
