#!/usr/bin/env python3
"""Deterministic PR Evidence Bundle gate for factory-core.

Standard library only. Reads a pull request body and checks that it carries the
six Evidence Bundle sections from review/evidence-bundle.md, filled out:

    python3 scripts/check_evidence_bundle.py --file pr_body.md
    python3 scripts/check_evidence_bundle.py --stdin < pr_body.md
    python3 scripts/check_evidence_bundle.py --env PR_BODY

Required sections (markdown headings, level 2 or 3, case-insensitive; a qualifier
such as "(all exit 0)" after the name is allowed):
  Intent, What changed, Gates run, Evidence, Risk tier, Not verified

Checks:
  EB001  required section is missing (or only present at an unsupported level)
  EB002  section is empty or whitespace-only
  EB003  section is an unedited placeholder (HTML comment only, template
         guidance text, TODO / TBD / ellipsis, or a bare <placeholder>)
  EB004  Risk tier does not name a valid tier (low, medium, high, always-human)
  EB005  Risk tier still lists every tier instead of choosing one

Headings inside fenced code blocks and HTML comments are ignored.

Exit codes: 0 clean, 1 the bundle is incomplete, 2 usage or input error.
Every problem is printed as "source: [CODE] message".
"""

from __future__ import annotations

import argparse
import os
import re
import sys

SECTIONS = ["Intent", "What changed", "Gates run", "Evidence", "Risk tier", "Not verified"]
TIERS = ["low", "medium", "high", "always-human"]
RISK_SECTION = "Risk tier"
ALLOWED_LEVELS = (2, 3)

TICK = chr(96)
FENCE_RE = re.compile(r"^ {0,3}(" + TICK + r"{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*?)[ \t]*$")
TRAILING_HASHES_RE = re.compile(r"[ \t]+#+$")
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
TIER_RE = re.compile(r"(?<![\w-])(low|medium|high|always[- ]human)(?![\w-])", re.IGNORECASE)
BARE_PLACEHOLDER_RE = re.compile(r"^(?:todo|tbd|tba|fixme|\.{2,}|…|-|_no response_|<[^<>]*>|\[[^\[\]]*\])$", re.IGNORECASE)

# Guidance text shipped in review/evidence-bundle.md. Pasting it unedited is a placeholder.
GUIDANCE = {
    "Intent": "One sentence: what this change is for, and the issue or plan it follows.",
    "What changed": "Files and behavior, in plain words. Call out anything outside the plan.",
    "Gates run": "Commands run and results: lint, types, tests, docs, repo-specific checks "
    "(for example pixi run verify-agent), and CI status on the latest commit.",
    "Evidence": "Test output, sim run, plot or screenshot that shows it works. "
    "For hardware-dependent changes: what was verified in simulation or on a bench, "
    "what needs the real hardware, and what remains unverified.",
    "Risk tier": "low / medium / high / always-human, and why. Round up when unsure. "
    "Name any always-human trigger the diff touches.",
    "Not verified": "What was not checked, and why.",
}


def norm_words(text: str) -> str:
    """Lowercase, drop inline-code ticks and collapse whitespace for comparisons."""
    return " ".join(text.replace(TICK, "").lower().split())


def norm_heading(text: str) -> str:
    text = TRAILING_HASHES_RE.sub("", text.strip())
    text = re.sub(r"[*_]+", "", text)
    text = text.strip().rstrip(":").strip()
    return " ".join(text.lower().split())


# A heading names a section when it equals the section name, optionally followed by a
# qualifier such as "(all exit 0)", ": notes" or " - notes". "Evidence of nothing" and
# "Evidence-based" are different headings.
QUALIFIER = r"(?:\s*[:(].*|\s+[-\u2013\u2014]\s.*)?"
SECTION_PATTERNS = {name: re.compile("^" + re.escape(norm_heading(name)) + QUALIFIER + "$") for name in SECTIONS}


def section_for(heading_text: str) -> str | None:
    """Return the required section a normalized heading text names, or None."""
    for name, pattern in SECTION_PATTERNS.items():
        if pattern.match(heading_text):
            return name
    return None


def split_lines(body: str) -> list[str]:
    return body.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def mask_lines(lines: list[str]) -> list[str]:
    """Return a kind per line: 'fence' (code block incl. fences), 'comment' or 'text'."""
    kinds = ["text"] * len(lines)
    open_char = ""
    open_len = 0
    in_comment = False
    for i, line in enumerate(lines):
        if open_char:
            kinds[i] = "fence"
            m = FENCE_RE.match(line)
            if m and m.group(1)[0] == open_char and len(m.group(1)) >= open_len and not m.group(2).strip():
                open_char = ""
            continue
        if in_comment:
            kinds[i] = "comment"
            if "-->" in line:
                in_comment = False
            continue
        m = FENCE_RE.match(line)
        if m and not (m.group(1)[0] == TICK and TICK in m.group(2)):
            open_char, open_len = m.group(1)[0], len(m.group(1))
            kinds[i] = "fence"
            continue
        # A comment may open here (and may close on the same line).
        stripped = COMMENT_RE.sub("", line)
        if "<!--" in stripped:
            in_comment = True
            kinds[i] = "text" if stripped.split("<!--", 1)[0].strip() else "comment"
    return kinds


def find_headings(lines: list[str], kinds: list[str]) -> list[tuple[int, int, str | None]]:
    """Return (line index, level, section name or None) for headings outside fences and comments."""
    found = []
    for i, line in enumerate(lines):
        if kinds[i] != "text":
            continue
        m = HEADING_RE.match(line)
        if m:
            found.append((i, len(m.group(1)), section_for(norm_heading(COMMENT_RE.sub("", m.group(2))))))
    return found


def section_content(lines: list[str], kinds: list[str], start: int, end: int) -> tuple[str, bool]:
    """Return (text with HTML comments removed, saw_comment) for lines[start:end]."""
    parts = []
    saw_comment = False
    for i in range(start, end):
        if kinds[i] == "fence":
            parts.append(lines[i])
            continue
        if kinds[i] == "comment":
            saw_comment = True
            continue
        cleaned = COMMENT_RE.sub("", lines[i])
        if cleaned != lines[i]:
            saw_comment = True
        parts.append(cleaned)
    return "\n".join(parts).strip(), saw_comment


def is_placeholder(name: str, text: str) -> bool:
    flat = norm_words(text)
    if not flat:
        return False
    if BARE_PLACEHOLDER_RE.match(flat):
        return True
    guidance = norm_words(GUIDANCE[name])
    return flat == guidance or (len(flat) >= 12 and guidance.startswith(flat))


def check_bundle(body: str, source: str) -> list[str]:
    """Return a list of 'source: [CODE] message' errors (empty when the bundle is complete)."""
    errors: list[str] = []
    lines = split_lines(body)
    kinds = mask_lines(lines)
    headings = find_headings(lines, kinds)

    for name in SECTIONS:
        matches = [(i, lvl) for i, lvl, section in headings if section == name]
        usable = [(i, lvl) for i, lvl in matches if lvl in ALLOWED_LEVELS]
        if not usable:
            hint = ""
            if matches:
                hint = f" (found a level-{matches[0][1]} heading; use a level 2 or 3 heading)"
            errors.append(
                f"{source}: [EB001] missing required section '{name}': add a '## {name}' heading{hint}"
            )
            continue
        start, level = usable[0]
        end = len(lines)
        for j, lvl, section in headings:
            if j > start and (lvl <= level or section is not None):
                end = j
                break
        content, saw_comment = section_content(lines, kinds, start + 1, end)
        line_no = start + 1
        if not content:
            if saw_comment:
                errors.append(
                    f"{source}:{line_no}: [EB003] section '{name}' is an unedited placeholder "
                    "(only an HTML comment): replace it with real content"
                )
            else:
                errors.append(f"{source}:{line_no}: [EB002] section '{name}' is empty")
            continue
        if is_placeholder(name, content):
            errors.append(
                f"{source}:{line_no}: [EB003] section '{name}' is an unedited placeholder: "
                "replace it with real content"
            )
            continue
        if name == RISK_SECTION:
            named = {t.lower().replace(" ", "-") for t in TIER_RE.findall(content)}
            if len(named) == len(TIERS):
                errors.append(
                    f"{source}:{line_no}: [EB005] section '{name}' still lists every tier: "
                    f"choose one of {', '.join(TIERS)} and say why"
                )
            elif not named:
                errors.append(
                    f"{source}:{line_no}: [EB004] section '{name}' does not name a valid tier: "
                    f"use one of {', '.join(TIERS)}"
                )
    return errors


def read_body(args: argparse.Namespace) -> tuple[str, str]:
    if args.file is not None:
        try:
            with open(args.file, encoding="utf-8") as handle:
                return handle.read(), args.file
        except (OSError, UnicodeDecodeError) as exc:
            raise SystemExit(f"error: cannot read '{args.file}': {exc}") from exc
    if args.stdin:
        return sys.stdin.read(), "stdin"
    value = os.environ.get(args.env)
    if value is None:
        raise SystemExit(f"error: environment variable '{args.env}' is not set")
    return value, f"env:{args.env}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--file", help="read the PR body from this file")
    source.add_argument("--stdin", action="store_true", help="read the PR body from standard input")
    source.add_argument("--env", metavar="VAR", help="read the PR body from this environment variable")
    args = parser.parse_args(argv)
    try:
        body, label = read_body(args)
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            return 2
        raise
    errors = check_bundle(body, label)
    if errors:
        for err in errors:
            print(err)
        print(f"check_evidence_bundle: FAILED with {len(errors)} error(s)")
        return 1
    print(f"check_evidence_bundle: OK ({len(SECTIONS)} sections present and filled out)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
