"""Tests for decision skill wiring and scripts/prune_skills.py."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def run(script, *args):
    proc = subprocess.run(
        [sys.executable, str(REPO / "scripts" / script), *map(str, args)],
        capture_output=True,
        text=True,
    )
    return proc.returncode, proc.stdout + proc.stderr


class PruneSkillsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "tests").mkdir()
        (self.root / "tests" / "test_layers.py").write_text("", encoding="utf-8")
        (self.root / "skills").mkdir()
        self.doc = self.root / "skills" / "design.md"

    def write(self, text):
        self.doc.write_bytes(text.encode("utf-8"))

    def content(self):
        return self.doc.read_bytes().decode("utf-8")

    def prune(self, *args):
        return run("prune_skills.py", "--root", self.root, *args)

    def test_default_reports_without_changing_files(self):
        original = "# Design\n\n<!-- enforced-by: tests/test_layers.py -->\n- Respect the layers.\n"
        self.write(original)
        code, out = self.prune()
        self.assertEqual(code, 0, out)
        self.assertIn("skills/design.md:3: PRUNABLE", out)
        self.assertEqual(self.content(), original)
        code, out = self.prune("--check")
        self.assertEqual(code, 1, out)

    def test_apply_removes_only_marked_instructions(self):
        self.write(lines(
            "# Design",
            "",
            "- Keep this judgment.",
            "<!-- enforced-by: tests/test_layers.py -->",
            "- Respect the layers.",
            "  Include nested modules.",
            "- Keep this too.",
            "",
            "<!-- enforced-by: tests/test_layers.py -->",
            "A covered paragraph",
            "on two lines.",
            "",
            "Choose the simpler design when both work.",
        ))
        code, out = self.prune("--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.content(), lines(
            "# Design",
            "",
            "- Keep this judgment.",
            "- Keep this too.",
            "",
            "Choose the simpler design when both work.",
        ))
        code, out = self.prune("--check")
        self.assertEqual(code, 0, out)

    def test_mentioned_checks_are_review_only(self):
        original = lines("Follow the rules checked by " + chr(96) + "tests/test_layers.py" + chr(96) + ".")
        self.write(original)
        code, out = self.prune("--apply")
        self.assertEqual(code, 0, out)
        self.assertIn("REVIEW", out)
        self.assertIn("tests/test_layers.py", out)
        self.assertEqual(self.content(), original)

    def test_fenced_examples_are_ignored(self):
        fence = chr(96) * 3
        original = lines(fence + "markdown", "<!-- enforced-by: tests/missing.py -->", "- Example instruction.", fence)
        self.write(original)
        code, out = self.prune("--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.content(), original)

    def test_invalid_annotations_fail_without_any_changes(self):
        valid = lines("<!-- enforced-by: tests/test_layers.py -->", "- Respect the layers.")
        cases = [
            "<!-- enforced-by: tests/missing.py -->\n- Missing check.\n",
            "<!-- enforced-by: -->\n- Empty check.\n",
            "<!-- enforced-by: ../outside.py -->\n- Outside check.\n",
            "<!-- enforced-by: skills/design.md -->\n- Self check.\n",
            "<!-- enforced-by tests/test_layers.py -->\n- Malformed.\n",
            "<!-- enforced-by: tests/test_layers.py -->\n\n- Detached.\n",
            "<!-- enforced-by: tests/test_layers.py -->\n## Heading\n",
            "<!-- enforced-by: tests/test_layers.py -->",
            "<!-- enforced-by: tests/test_layers.py -->\n- Parent.\n\n  Continued paragraph.\n",
        ]
        other = self.root / "AGENTS.md"
        for case in cases:
            with self.subTest(case=case):
                other.write_text(valid, encoding="utf-8")
                broken = case
                self.write(broken)
                code, out = self.prune("--apply")
                self.assertEqual(code, 2, out)
                self.assertIn("no files changed", out)
                self.assertEqual(other.read_text(encoding="utf-8"), valid)
                self.assertEqual(self.content(), broken)

    def test_explicit_paths_for_an_adopting_repository(self):
        custom = self.root / "CONTEXT.md"
        custom.write_text(lines("<!-- enforced-by: tests/test_layers.py -->", "Respect the layers."), encoding="utf-8")
        code, out = self.prune("CONTEXT.md", "--check")
        self.assertEqual(code, 1, out)
        code, out = self.prune("CONTEXT.md", "--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(custom.read_text(encoding="utf-8"), "")
        code, out = self.prune("../CONTEXT.md")
        self.assertEqual(code, 2, out)

    def test_preserves_crlf_line_endings(self):
        self.write("Keep first.\r\n<!-- enforced-by: tests/test_layers.py -->\r\n- Remove.\r\nKeep last.\r\n")
        code, out = self.prune("--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.content(), "Keep first.\r\nKeep last.\r\n")


def lines(*items):
    return "".join(item + "\n" for item in items)


class DecisionDocsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "repo"
        shutil.copytree(REPO, self.root, ignore=shutil.ignore_patterns(".git", "__pycache__"))

    def check(self):
        return run("check_docs.py", "--root", self.root)

    def test_idea_recipe_researches_before_planning(self):
        text = (self.root / "prompts" / "run-idea.md").read_text(encoding="utf-8")
        station = text.split("## Station 1 — Scope & Plan", 1)[1].split("## Station 2", 1)[0]
        self.assertLess(station.index("skills/empirical-research.md"), station.index("Write a short plan:"))
        code, out = self.check()
        self.assertEqual(code, 0, out)

    def test_missing_skill_fails(self):
        (self.root / "skills" / "design-principles.md").unlink()
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("[DEC001]", out)
        self.assertIn("skills/design-principles.md", out)

    def test_removed_recipe_step_fails(self):
        p = self.root / "prompts" / "run-idea.md"
        text = p.read_text(encoding="utf-8")
        start = text.index("2. **Check the idea against the project.**")
        end = text.index("3. Write a short plan:")
        p.write_text(text[:start] + text[end:], encoding="utf-8")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("[DEC003]", out)
        self.assertIn("prompts/run-idea.md", out)

    def test_missing_subsystem_template_fails(self):
        p = self.root / "skills" / "project-goals.md"
        p.write_text(p.read_text(encoding="utf-8").replace("### Subsystems", "### Components"), encoding="utf-8")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("[DEC003]", out)
        self.assertIn("subsystems", out)

    def test_docs_check_reports_invalid_and_pending_pruning(self):
        p = self.root / "prompts" / "plan.md"
        original = p.read_text(encoding="utf-8")
        p.write_text(original + "\n<!-- enforced-by: scripts/check_docs.py -->\nKeep links valid.\n", encoding="utf-8")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("[PRN002]", out)
        p.write_text(original + "\n<!-- enforced-by: scripts/missing.py -->\nKeep links valid.\n", encoding="utf-8")
        code, out = self.check()
        self.assertEqual(code, 1, out)
        self.assertIn("[PRN001]", out)
        self.assertIn("scripts/missing.py", out)


if __name__ == "__main__":
    unittest.main()
