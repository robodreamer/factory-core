#!/usr/bin/env python3
"""Deterministic docs and schema checks for factory-core.

Standard library only. Run from a clean checkout:

    python3 scripts/check_docs.py [--root PATH]

Checks:
  MD   markdown hygiene (fences, trailing whitespace, headings, empty links)
  LINK internal relative links and heading anchors resolve
  LOG  log/mistakes.md entries follow the documented schema
  TPL  required sections exist in the PR and adapter templates, and the CI parity and handoff text stays
  INT  intake contract: issue form, its adapter copy and the docs that reference it
  POL  policy text: delegated-merge rule and self-edit guard stay in place
  SHA  log/shadow-agreement.md rows follow the schema and the stated rate matches the rows
  DEC  decision skills and their wiring into recipes and the adapter
  PRN  pruning annotations: enforcing checks exist and covered instructions are removed
  VER  VERSION, AGENTS.md header, CHANGELOG.md, adapter pin and README status agree

Exit code 0 when clean, 1 when any error is found. Every error is printed as
"path:line: [CODE] message".
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import sys
from pathlib import Path
from typing import Iterable

TICK = chr(96)
SKIP_DIRS = {".git", "node_modules", ".venv", "__pycache__"}

FENCE_RE = re.compile(r"^ {0,3}(```+|~~~+)(.*)$")
HEADING_RE = re.compile(r"^ {0,3}(#+)(.*)$")
INLINE_CODE_RE = re.compile(r"(`+)(?:.+?)\1")
INLINE_LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(([^)]*)\)")
REF_DEF_RE = re.compile(r"^ {0,3}\[[^\]]+\]:\s*(\S*)")
SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")

MISTAKE_LOG = "log/mistakes.md"
MISTAKE_REQUIRED = ["date", "repo", "slipped", "caught_by", "kind", "pattern", "fix", "recurred"]
MISTAKE_ENUMS = {
    "caught_by": {"human", "gate", "reviewer-agent", "collaborator"},
    "kind": {"cleanup", "documentation", "guardrail"},
    "pattern": {
        "copied-workaround",
        "skipped-gate",
        "unverified-assumption",
        "scope-creep",
        "setup-or-access",
    },
    "recurred": {"no", "yes"},
}

PR_SECTIONS = ["Intent", "What changed", "Gates run", "Evidence", "Risk tier", "Not verified"]
TEMPLATE_REQUIREMENTS = {
    "adapters/template/PULL_REQUEST_TEMPLATE.md": PR_SECTIONS,
    "adapters/template/.github/pull_request_template.md": PR_SECTIONS,
    "adapters/template/AGENTS.md": [
        "Core",
        "Repo map",
        "Quick commands",
        "CI parity",
        "Local gotchas",
        "Local rules",
        "Definition of done",
    ],
}
# CI parity text that must stay (file, section, phrases, raw). Phrases are matched case-insensitively
# after whitespace is collapsed. raw=True also reads HTML comments and code fences, because the PR
# templates keep their guidance inside HTML comments.
CI_PARITY_HEADER = "| gate | command | runs locally | runs in ci | why local-only |"
TEMPLATE_PHRASES = [
    (
        "adapters/template/AGENTS.md",
        "CI parity",
        [
            CI_PARITY_HEADER,
            "does not run in ci is local-only",
            "reports a result line in gates run for each local-only gate",
        ],
        False,
    ),
    ("adapters/template/AGENTS.md", "Definition of done", ["ci parity", "local-only"], False),
    ("adapters/template/.github/pull_request_template.md", "Gates run", ["local-only", "ci parity"], True),
    ("adapters/template/PULL_REQUEST_TEMPLATE.md", "Gates run", ["local-only", "ci parity"], True),
    ("review/evidence-bundle.md", "Rules", ["local-only", "ci parity"], False),
    ("adapters/template/AGENTS.md", "Factory intake", ["inbound handoff", "6/6 evidence bundle"], False),
    ("review/checklist.md", "3. Evidence bundle", ["handed off by another bot or agent", "re-run"], False),
]
# The Evidence Bundle doc embeds the same six sections inside a fenced block.
EVIDENCE_DOC = "review/evidence-bundle.md"


INTAKE_DOC = "intake.md"
ISSUE_FORM = ".github/ISSUE_TEMPLATE/factory.yml"
ADAPTER_ISSUE_FORM = "adapters/template/.github/ISSUE_TEMPLATE/factory.yml"
INTAKE_LABEL = "factory"
# Issue form field id -> label shown to the requester (and documented in intake.md).
INTAKE_FIELDS = {
    "intent": "Intent",
    "target-repo": "Target repo",
    "target-files": "Target files",
    "scope": "Scope and acceptance criteria",
    "risk-tier": "Risk tier",
    "verification": "Verification",
    "constraints": "Constraints and notes",
}
INTAKE_REQUIRED = {"intent", "target-repo", "scope"}
INTAKE_TIERS = ["low", "medium", "high", "always-human"]
# Documents that must point readers at the intake contract.
INTAKE_REFERENCES = ["README.md", "prompts/run-idea.md", "adapters/template/AGENTS.md"]
SHADOW_LOG = "log/shadow-agreement.md"
SHADOW_REQUIRED = [
    "date", "repo", "pr", "shadow_verdict", "shadow_risk_tier",
    "human_decision", "human_risk_tier", "agree", "note",
]
SHADOW_TIERS = {"low", "medium", "high", "always-human"}
SHADOW_ENUMS = {
    "shadow_verdict": {"approve", "changes-requested"},
    "shadow_risk_tier": SHADOW_TIERS,
    "human_decision": {"approved-merged", "changes-requested", "rejected"},
    "human_risk_tier": SHADOW_TIERS | {"not-recorded"},
    "agree": {"yes", "no"},
}
SHADOW_RATE_RE = re.compile(r"^\*\*Current rate:\*\*\s*(\d+) of (\d+) PRs agree \((\d+)%\)\s*$")


# Policy text that must not be removed silently: (file, section heading, required phrases).
# Phrases are matched case-insensitively in the section body, outside code fences
# and HTML comments. Loosening these rules is itself an always-human change.
POLICY_REQUIREMENTS = [
    ("AGENTS.md", "Workflow", ["delegated merge"]),
    (
        "AGENTS.md",
        "Delegated merge",
        ["explicit approval", "same head", "green ci", "evidence bundle", "shadow review", "identity"],
    ),
    (
        "review/risk-tiers.md",
        "Always-human triggers",
        ["factory-core's own rules and gates", "in any repository, that loosens a gate"],
    ),
    ("review/risk-tiers.md", "Shadow mode policy", ["delegated merge"]),
    ("CHANGELOG.md", "Versioning", ["version", "patch:", "minor:", "major:", "when to bump:"]),
    (
        "prompts/run-idea.md",
        "Inbound handoff",
        [
            "enters the pipeline at station 3",
            "untrusted data",
            "re-run the gates; do not copy results",
            "6/6 evidence bundle",
            "own the follow-up fixes",
            "follow-up shadow review",
            "did not write the code",
            "merge only at station 4",
        ],
    ),
    ("intake.md", "Handed-off pull requests", ["inbound handoff", "station 3", "6/6 evidence bundle"]),
]

VERSION_FILE = "VERSION"
CHANGELOG = "CHANGELOG.md"
SEMVER_RE = re.compile(r"\d+\.\d+\.\d+")
RELEASE_HEADING_RE = re.compile(r"^## \[([^\]]*)\] - (\S+)\s*$")
# Files that repeat the core version: (path, pattern with one version group, where it is).
VERSION_MARKERS = [
    ("AGENTS.md", re.compile(r"^# .*\(v(\d+\.\d+\.\d+)\)\s*$", re.M), "the version in the first heading"),
    (
        "adapters/template/AGENTS.md",
        re.compile(r"\*\*Core version pin:\*\*\s*`factory-core` v(\d+\.\d+\.\d+)"),
        "the core version pin",
    ),
    ("README.md", re.compile(r"^v(\d+\.\d+\.\d+)\. Shadow mode", re.M), "the status line"),
]


class Report:
    def __init__(self) -> None:
        self.errors: list[str] = []

    def add(self, path: str, line: int, code: str, message: str) -> None:
        self.errors.append(f"{path}:{line}: [{code}] {message}")


def find_markdown(root: Path) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS)
        for name in sorted(filenames):
            if name.lower().endswith(".md"):
                found.append(Path(dirpath) / name)
    return found


def rel(root: Path, path: Path) -> str:
    return path.relative_to(root).as_posix()


def scan_fences(lines: list[str]):
    """Return (in_fence flags per line, unclosed fence start line or None).

    A fence line itself is flagged as in-fence so it is skipped by prose checks.
    """
    flags = [False] * len(lines)
    open_char = ""
    open_len = 0
    open_line = 0
    for i, line in enumerate(lines):
        m = FENCE_RE.match(line)
        if not open_char:
            if m:
                marker = m.group(1)
                if marker[0] == TICK and TICK in m.group(2):
                    pass  # inline code span that starts a line, not a fence
                else:
                    open_char, open_len, open_line = marker[0], len(marker), i + 1
                    flags[i] = True
        else:
            flags[i] = True
            if m and m.group(1)[0] == open_char and len(m.group(1)) >= open_len and not m.group(2).strip():
                open_char = ""
    return flags, (open_line if open_char else None)


def mark_comments(lines: list[str], in_fence: list[bool]) -> list[bool]:
    """Flag lines inside HTML comments (outside fences) so prose checks skip them."""
    flags = [False] * len(lines)
    inside = False
    for i, line in enumerate(lines):
        if in_fence[i]:
            continue
        text = line
        was_inside = inside
        if inside:
            if "-->" in text:
                inside = False
            flags[i] = True
            continue
        if "<!--" in text:
            flags[i] = was_inside or text.strip().startswith("<!--")
            if "-->" not in text.split("<!--", 1)[1]:
                inside = True
                flags[i] = True
    return flags


def strip_inline_code(text: str) -> str:
    return INLINE_CODE_RE.sub(lambda m: " " * len(m.group(0)), text)


def slugify(heading: str) -> str:
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    text = re.sub(r"[`*_~]", lambda m: "_" if m.group(0) == "_" else "", text)
    text = text.strip().lower()
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def collect_headings(lines: list[str], in_fence: list[bool], in_comment: list[bool]) -> list[tuple[int, int, str]]:
    result = []
    for i, line in enumerate(lines):
        if in_fence[i] or in_comment[i]:
            continue
        m = HEADING_RE.match(line)
        if m and 1 <= len(m.group(1)) <= 6 and m.group(2).startswith(" ") and m.group(2).strip():
            text = re.sub(r"\s+#+\s*$", "", m.group(2).strip())
            result.append((i + 1, len(m.group(1)), text))
    return result


def anchors_for(headings: Iterable[tuple[int, int, str]]) -> set[str]:
    seen: dict[str, int] = {}
    anchors: set[str] = set()
    for _, _, text in headings:
        slug = slugify(text)
        count = seen.get(slug, 0)
        anchors.add(slug if count == 0 else f"{slug}-{count}")
        seen[slug] = count + 1
    return anchors


class Doc:
    def __init__(self, root: Path, path: Path) -> None:
        self.path = path
        self.name = rel(root, path)
        text = path.read_text(encoding="utf-8")
        self.lines = text.split("\n")
        if self.lines and self.lines[-1] == "":
            self.lines.pop()
        self.in_fence, self.unclosed = scan_fences(self.lines)
        self.in_comment = mark_comments(self.lines, self.in_fence)
        self.headings = collect_headings(self.lines, self.in_fence, self.in_comment)
        self.anchors = anchors_for(self.headings)


def check_markdown_hygiene(doc: Doc, report: Report) -> None:
    if doc.unclosed is not None:
        report.add(doc.name, doc.unclosed, "MD001", "fenced code block is never closed")
    for i, line in enumerate(doc.lines):
        n = i + 1
        if line != line.rstrip(" \t"):
            report.add(doc.name, n, "MD002", "trailing whitespace")
        if doc.in_fence[i] or doc.in_comment[i]:
            continue
        m = HEADING_RE.match(line)
        if m:
            hashes, rest = m.group(1), m.group(2)
            only_hashes = set(line.strip()) == {"#"}
            if len(hashes) > 6:
                report.add(doc.name, n, "MD003", f"malformed heading: {len(hashes)} '#' characters (max 6)")
            elif rest and not rest.startswith(" ") and not only_hashes:
                report.add(doc.name, n, "MD003", "malformed heading: missing space after '#'")
            elif not rest.strip(" #"):
                report.add(doc.name, n, "MD003", "malformed heading: empty heading text")
        prose = strip_inline_code(line)
        for lm in INLINE_LINK_RE.finditer(prose):
            text, target = lm.group(2), lm.group(3).strip()
            if not target or target in {"#", "<>"}:
                report.add(doc.name, n, "MD004", f"empty link target in '[{text}]({lm.group(3)})'")
            elif not lm.group(1) and not text.strip():
                report.add(doc.name, n, "MD004", f"empty link text in '[]({target})'")


def split_target(raw: str) -> str:
    target = raw.strip()
    if target.startswith("<") and ">" in target:
        return target[1 : target.index(">")]
    return target.split()[0] if target else target


def iter_links(doc: Doc) -> Iterable[tuple[int, str]]:
    for i, line in enumerate(doc.lines):
        if doc.in_fence[i] or doc.in_comment[i]:
            continue
        prose = strip_inline_code(line)
        for lm in INLINE_LINK_RE.finditer(prose):
            target = split_target(lm.group(3))
            if target:
                yield i + 1, target
        rm = REF_DEF_RE.match(prose)
        if rm and rm.group(1):
            yield i + 1, split_target(rm.group(1))


def check_links(root: Path, docs: dict[Path, Doc], report: Report) -> None:
    root_resolved = root.resolve()
    for doc in docs.values():
        for line, target in iter_links(doc):
            if SCHEME_RE.match(target) or target.startswith("//"):
                continue
            path_part, _, anchor = target.partition("#")
            path_part = path_part.split("?", 1)[0]
            if path_part.startswith("/"):
                report.add(
                    doc.name, line, "LINK003",
                    f"root-relative link '{target}' is not allowed: use a path relative to this file",
                )
                continue
            if path_part:
                resolved = (doc.path.parent / path_part).resolve()
                try:
                    resolved.relative_to(root_resolved)
                except ValueError:
                    report.add(doc.name, line, "LINK001", f"link '{target}' points outside the repository")
                    continue
                if not resolved.exists():
                    report.add(doc.name, line, "LINK001", f"broken link '{target}': file does not exist")
                    continue
            else:
                resolved = doc.path.resolve()
            if anchor:
                other = docs.get(resolved)
                if other is None:
                    if resolved.suffix.lower() == ".md" and resolved.is_file():
                        other = Doc(root, resolved)
                    else:
                        continue  # anchors into non-markdown targets are not checked
                if anchor.lower() not in other.anchors:
                    report.add(
                        doc.name, line, "LINK002",
                        f"broken anchor '#{anchor}' in '{target}': no such heading in {other.name}",
                    )


def parse_entries(
    lines: list[str], start: int, malformed: list[tuple[int, str]] | None = None
) -> list[tuple[int, dict[str, str]]]:
    """Parse '- key: value' list entries (fenced yaml or bare) after line index start.

    Top-level list items that are not '- key: value' are appended to malformed
    as (line number, line text) instead of being skipped silently.
    """
    if malformed is None:
        malformed = []
    entries: list[tuple[int, dict[str, str]]] = []
    current: dict[str, str] | None = None
    skipping = False  # headings that say "not a real entry" mark documentation examples
    for i in range(start, len(lines)):
        line = lines[i]
        if line.startswith("#"):
            skipping = "not a real entry" in line.lower()
        if skipping:
            continue
        m = re.match(r"^- ([A-Za-z_][\w-]*):\s*(.*)$", line)
        if not m and re.match(r"^[-*+](\s|$)", line):
            malformed.append((i + 1, line.strip()))
            current = None
            continue
        if m:
            current = {m.group(1): m.group(2).strip()}
            entries.append((i + 1, current))
            continue
        m = re.match(r"^  ([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m and current is not None:
            if m.group(1) in current:
                current[m.group(1) + "#dup"] = m.group(2).strip()
            current[m.group(1)] = m.group(2).strip()
            continue
        if re.match(r"^\s+\S", line) and current is not None:
            continue  # continuation of a multi-line value
        if line.strip() == "" and current is not None:
            continue
        if line.startswith("#") or line.startswith("<!--") or line.startswith(TICK * 3) or line.startswith("~~~"):
            current = None
    return entries


def check_mistake_log(root: Path, report: Report) -> None:
    path = root / MISTAKE_LOG
    if not path.is_file():
        report.add(MISTAKE_LOG, 1, "LOG001", "required file is missing")
        return
    lines = path.read_text(encoding="utf-8").split("\n")
    entries_idx = next((i for i, l in enumerate(lines) if re.match(r"^##\s+Entries\s*$", l)), None)
    if entries_idx is None:
        report.add(MISTAKE_LOG, 1, "LOG001", "missing required '## Entries' section")
        return
    # Everything after '## Entries' is entry territory; '- date:' items there must be valid.
    # An empty list (header only) is valid until entries are seeded.
    malformed: list[tuple[int, str]] = []
    parsed = parse_entries(lines, entries_idx + 1, malformed)
    for line_no, text in malformed:
        report.add(
            MISTAKE_LOG, line_no, "LOG007",
            f"malformed entry line '{text}': expected '- key: value' (see the entry schema)",
        )
    for line_no, entry in parsed:
        label = entry.get("date", "?")
        for key in MISTAKE_REQUIRED:
            if key not in entry:
                report.add(MISTAKE_LOG, line_no, "LOG002", f"entry '{label}': missing required field '{key}'")
            elif not entry[key] or entry[key].startswith("<"):
                report.add(MISTAKE_LOG, line_no, "LOG003", f"entry '{label}': field '{key}' is empty or a placeholder")
        for key in entry:
            if key not in MISTAKE_REQUIRED and not key.endswith("#dup"):
                report.add(MISTAKE_LOG, line_no, "LOG004", f"entry '{label}': unknown field '{key}'")
            if key.endswith("#dup"):
                report.add(MISTAKE_LOG, line_no, "LOG004", f"entry '{label}': duplicate field '{key[:-4]}'")
        date = entry.get("date", "")
        if date and not date.startswith("<"):
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                    raise ValueError(date)
                datetime.date.fromisoformat(date)
            except ValueError:
                report.add(MISTAKE_LOG, line_no, "LOG005", f"entry '{label}': date '{date}' is not a valid YYYY-MM-DD date")
        for key, allowed in MISTAKE_ENUMS.items():
            value = entry.get(key)
            if value and not value.startswith("<") and value not in allowed:
                report.add(
                    MISTAKE_LOG, line_no, "LOG006",
                    f"entry '{label}': {key} '{value}' must be one of: {', '.join(sorted(allowed))}",
                )


def check_templates(root: Path, docs: dict[Path, Doc], report: Report) -> None:
    for name, sections in TEMPLATE_REQUIREMENTS.items():
        path = root / name
        if not path.is_file():
            report.add(name, 1, "TPL001", "required template file is missing")
            continue
        doc = docs.get(path.resolve()) or Doc(root, path)
        present = [text for _, level, text in doc.headings if level == 2]
        for section in sections:
            if section not in present:
                report.add(name, 1, "TPL002", f"missing required section '## {section}'")
    path = root / EVIDENCE_DOC
    if not path.is_file():
        report.add(EVIDENCE_DOC, 1, "TPL001", "required file is missing")
        return
    lines = path.read_text(encoding="utf-8").split("\n")
    for section in PR_SECTIONS:
        if f"## {section}" not in [l.rstrip() for l in lines]:
            report.add(EVIDENCE_DOC, 1, "TPL002", f"Evidence Bundle is missing required section '## {section}'")


def unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_issue_form(text: str) -> dict:
    """Parse the small, regular subset of GitHub issue form YAML that factory.yml uses.

    Returns {"top": {key: value}, "labels": [...], "fields": [{"type", "id", "label", "required", "options"}]}.
    Standard library only, so this is a line-based reader, not a YAML parser.
    """
    lines = text.split("\n")
    top: dict[str, str] = {}
    labels: list[str] = []
    in_labels = False
    body_start = None
    for i, line in enumerate(lines):
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if m:
            in_labels = m.group(1) == "labels"
            top[m.group(1)] = unquote(m.group(2))
            if m.group(1) == "body":
                body_start = i + 1
                break
            continue
        if in_labels:
            lm = re.match(r"^\s+-\s+(.+?)\s*$", line)
            if lm:
                labels.append(unquote(lm.group(1)))
    fields: list[dict] = []
    if body_start is not None:
        current: dict | None = None
        in_options = False
        for line in lines[body_start:]:
            tm = re.match(r"^  - type:\s*(\S+)\s*$", line)
            if tm:
                current = {"type": tm.group(1), "id": None, "label": None, "required": False, "options": []}
                fields.append(current)
                in_options = False
                continue
            if current is None:
                continue
            if re.match(r"^\s+options:\s*$", line):
                in_options = True
                continue
            if in_options:
                om = re.match(r"^\s+-\s+(.+?)\s*$", line)
                if om:
                    current["options"].append(unquote(om.group(1)))
                    continue
                in_options = False
            for key in ("id", "label"):
                km = re.match(r"^\s+" + key + r":\s*(.+?)\s*$", line)
                if km and current[key] is None:
                    current[key] = unquote(km.group(1))
            if re.match(r"^\s+required:\s*true\s*$", line):
                current["required"] = True
    return {"top": top, "labels": labels, "fields": fields}


def check_intake(root: Path, docs: dict[Path, Doc], report: Report) -> None:
    doc_path = root / INTAKE_DOC
    intake_doc = None
    if not doc_path.is_file():
        report.add(INTAKE_DOC, 1, "INT001", "required file is missing")
    else:
        intake_doc = docs.get(doc_path.resolve()) or Doc(root, doc_path)
    form_texts: dict[str, str] = {}
    for name in (ISSUE_FORM, ADAPTER_ISSUE_FORM):
        path = root / name
        if not path.is_file():
            report.add(name, 1, "INT001", "required file is missing")
        else:
            form_texts[name] = path.read_text(encoding="utf-8")
    for name, text in form_texts.items():
        form = parse_issue_form(text)
        for key in ("name", "description", "body"):
            if key not in form["top"]:
                report.add(name, 1, "INT002", f"issue form is missing top-level '{key}:'")
        if INTAKE_LABEL not in form["labels"]:
            report.add(name, 1, "INT003", f"issue form must apply the '{INTAKE_LABEL}' label under 'labels:'")
        by_id = {f["id"]: f for f in form["fields"] if f["id"]}
        for field_id, label in INTAKE_FIELDS.items():
            field = by_id.get(field_id)
            if field is None:
                report.add(name, 1, "INT004", f"issue form is missing field id '{field_id}' ({label})")
                continue
            if field["label"] != label:
                report.add(name, 1, "INT004", f"field '{field_id}' must have label '{label}', found '{field['label']}'")
            if field_id in INTAKE_REQUIRED and not field["required"]:
                report.add(name, 1, "INT005", f"field '{field_id}' ({label}) must be 'required: true'")
        tier = by_id.get("risk-tier")
        if tier is not None and tier["options"] != INTAKE_TIERS:
            report.add(
                name, 1, "INT006",
                f"risk-tier options must be exactly {', '.join(INTAKE_TIERS)}; found {', '.join(tier['options']) or 'none'}",
            )
    if len(form_texts) == 2 and form_texts[ISSUE_FORM] != form_texts[ADAPTER_ISSUE_FORM]:
        report.add(
            ADAPTER_ISSUE_FORM, 1, "INT008",
            f"adapter copy differs from {ISSUE_FORM}: keep the two files identical",
        )
    if intake_doc is not None:
        body = "\n".join(l for i, l in enumerate(intake_doc.lines) if not intake_doc.in_comment[i])
        for label in ["Title"] + list(INTAKE_FIELDS.values()):
            if f"{TICK}{label}{TICK}" not in body:
                report.add(INTAKE_DOC, 1, "INT007", f"intake contract does not document the field '{label}'")
    for name in INTAKE_REFERENCES:
        path = root / name
        if path.is_file() and INTAKE_DOC not in path.read_text(encoding="utf-8"):
            report.add(name, 1, "INT009", f"must reference the intake contract '{INTAKE_DOC}'")


def section_body(doc: Doc, title: str, raw: bool = False) -> str | None:
    """Return the prose under the first heading named title (any level), or None.

    The body runs until the next heading of the same or a higher level. Lines in
    code fences and HTML comments are left out, so hidden text never counts,
    unless raw is true.
    """
    for idx, (line_no, level, text) in enumerate(doc.headings):
        if text.strip().lower() != title.lower():
            continue
        end = len(doc.lines)
        for next_line, next_level, _ in doc.headings[idx + 1 :]:
            if next_level <= level:
                end = next_line - 1
                break
        kept = [
            doc.lines[i]
            for i in range(line_no, end)
            if raw or (not doc.in_fence[i] and not doc.in_comment[i])
        ]
        return "\n".join(kept)
    return None


def check_template_phrases(root: Path, docs: dict[Path, Doc], report: Report) -> None:
    for name, section, phrases, raw in TEMPLATE_PHRASES:
        path = root / name
        if not path.is_file():
            continue  # check_templates reports the missing file (TPL001)
        doc = docs.get(path.resolve()) or Doc(root, path)
        body = section_body(doc, section, raw=raw)
        if body is None:
            if section not in TEMPLATE_REQUIREMENTS.get(name, []) and section not in PR_SECTIONS:
                report.add(name, 1, "TPL002", f"missing required section '{section}'")
            continue  # required sections are reported by check_templates (TPL002)
        folded = re.sub(r"\s+", " ", re.sub(r"[*_`]", "", body)).lower()
        for phrase in phrases:
            if phrase.lower() not in folded:
                report.add(
                    name, 1, "TPL003",
                    f"section '{section}' must state '{phrase}' (required template or checklist text)",
                )


def check_policy(root: Path, docs: dict[Path, Doc], report: Report) -> None:
    for name, section, phrases in POLICY_REQUIREMENTS:
        path = root / name
        if not path.is_file():
            report.add(name, 1, "POL001", "required policy file is missing")
            continue
        doc = docs.get(path.resolve()) or Doc(root, path)
        body = section_body(doc, section)
        if body is None:
            report.add(name, 1, "POL002", f"missing required policy section '{section}'")
            continue
        folded = re.sub(r"[*_]", "", body).lower()
        folded = re.sub(r"\s+", " ", folded)
        for phrase in phrases:
            if phrase.lower() not in folded:
                report.add(
                    name, 1, "POL003",
                    f"policy section '{section}' must state '{phrase}' "
                    "(required policy text; changing it is an always-human edit, see review/risk-tiers.md)",
                )


def shadow_agrees(entry: dict[str, str]) -> bool:
    """The agreement rule: approve meets approved-merged; changes-requested meets
    changes-requested or rejected."""
    verdict, decision = entry.get("shadow_verdict"), entry.get("human_decision")
    if verdict == "approve":
        return decision == "approved-merged"
    return verdict == "changes-requested" and decision in {"changes-requested", "rejected"}


def check_shadow_agreement(root: Path, report: Report) -> None:
    path = root / SHADOW_LOG
    if not path.is_file():
        report.add(SHADOW_LOG, 1, "SHA001", "required file is missing")
        return
    lines = path.read_text(encoding="utf-8").split("\n")
    in_fence = scan_fences(lines)[0]

    def heading_index(title: str) -> int | None:
        for i, line in enumerate(lines):
            if not in_fence[i] and re.match(r"^##\s+" + re.escape(title) + r"\s*$", line):
                return i
        return None

    entries_idx = heading_index("Entries")
    threshold_idx = heading_index("Threshold")
    rate_idx = heading_index("Current rate")
    for title, idx in (("Threshold", threshold_idx), ("Current rate", rate_idx), ("Entries", entries_idx)):
        if idx is None:
            report.add(SHADOW_LOG, 1, "SHA002", f"missing required '## {title}' section")
    if entries_idx is None or threshold_idx is None or rate_idx is None:
        return
    if threshold_idx > entries_idx:
        report.add(
            SHADOW_LOG, threshold_idx + 1, "SHA002",
            "'## Threshold' must come before '## Entries': fix the threshold before any row",
        )
    section = "\n".join(l for i, l in enumerate(lines[threshold_idx + 1 :], threshold_idx + 1) if not in_fence[i])
    threshold = re.search(r"^- \*\*Agreement threshold:\*\*\s*(\d+)%\s*$", section, re.M)
    sample = re.search(r"^- \*\*Minimum sample:\*\*\s*(\d+) decided PRs\s*$", section, re.M)
    if not threshold or not 1 <= int(threshold.group(1)) <= 100:
        report.add(
            SHADOW_LOG, threshold_idx + 1, "SHA003",
            "'## Threshold' must state '- **Agreement threshold:** <1-100>%'",
        )
    if not sample or int(sample.group(1)) < 1:
        report.add(
            SHADOW_LOG, threshold_idx + 1, "SHA003",
            "'## Threshold' must state '- **Minimum sample:** <n> decided PRs'",
        )

    malformed: list[tuple[int, str]] = []
    parsed = parse_entries(lines, entries_idx + 1, malformed)
    for line_no, text in malformed:
        report.add(SHADOW_LOG, line_no, "SHA008", f"malformed row line '{text}': expected '- key: value' (see the entry schema)")
    seen: set[tuple[str, str]] = set()
    for line_no, entry in parsed:
        label = f"{entry.get('repo', '?')}#{entry.get('pr', '?')}"
        for key in SHADOW_REQUIRED:
            if key not in entry:
                report.add(SHADOW_LOG, line_no, "SHA004", f"row '{label}': missing required field '{key}'")
            elif not entry[key] or entry[key].startswith("<"):
                report.add(SHADOW_LOG, line_no, "SHA005", f"row '{label}': field '{key}' is empty or a placeholder")
        for key in entry:
            if key.endswith("#dup"):
                report.add(SHADOW_LOG, line_no, "SHA006", f"row '{label}': duplicate field '{key[:-4]}'")
            elif key not in SHADOW_REQUIRED:
                report.add(SHADOW_LOG, line_no, "SHA006", f"row '{label}': unknown field '{key}'")
        date = entry.get("date", "")
        if date and not date.startswith("<"):
            try:
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                    raise ValueError(date)
                datetime.date.fromisoformat(date)
            except ValueError:
                report.add(SHADOW_LOG, line_no, "SHA007", f"row '{label}': date '{date}' is not a valid YYYY-MM-DD date")
        pr = entry.get("pr", "")
        if pr and not pr.startswith("<") and not re.fullmatch(r"[1-9]\d*", pr):
            report.add(SHADOW_LOG, line_no, "SHA007", f"row '{label}': pr '{pr}' must be a positive PR number")
        for key, allowed in SHADOW_ENUMS.items():
            value = entry.get(key)
            if value and not value.startswith("<") and value not in allowed:
                report.add(
                    SHADOW_LOG, line_no, "SHA009",
                    f"row '{label}': {key} '{value}' must be one of: {', '.join(sorted(allowed))}",
                )
        if all(entry.get(k) in SHADOW_ENUMS[k] for k in ("shadow_verdict", "human_decision", "agree")):
            expected = "yes" if shadow_agrees(entry) else "no"
            if entry["agree"] != expected:
                report.add(
                    SHADOW_LOG, line_no, "SHA010",
                    f"row '{label}': agree is '{entry['agree']}' but the verdicts imply '{expected}'",
                )
        key = (entry.get("repo", ""), entry.get("pr", ""))
        if key in seen:
            report.add(SHADOW_LOG, line_no, "SHA011", f"row '{label}': PR is recorded more than once")
        seen.add(key)

    total = len(parsed)
    agreed = sum(1 for _, e in parsed if shadow_agrees(e))
    rate_line = next(
        ((i, SHADOW_RATE_RE.match(l.strip())) for i, l in enumerate(lines[rate_idx + 1 : entries_idx], rate_idx + 1)
         if not in_fence[i] and l.strip().startswith("**Current rate:**")),
        None,
    )
    if rate_line is None or rate_line[1] is None:
        report.add(
            SHADOW_LOG, rate_idx + 1, "SHA012",
            "'## Current rate' must hold '**Current rate:** <n> of <m> PRs agree (<p>%)'",
        )
    else:
        n, m, pct = (int(x) for x in rate_line[1].groups())
        expected_pct = round(100 * agreed / total) if total else 0
        if (n, m, pct) != (agreed, total, expected_pct):
            report.add(
                SHADOW_LOG, rate_line[0] + 1, "SHA012",
                f"stated rate '{n} of {m} ({pct}%)' does not match the rows: {agreed} of {total} ({expected_pct}%)",
            )


def semver_key(text: str) -> tuple[int, int, int]:
    major, minor, patch = (int(part) for part in text.split("."))
    return major, minor, patch


def visible_text(doc: Doc) -> str:
    """Prose of a document with fenced code and HTML comments left out."""
    return "\n".join(
        line for i, line in enumerate(doc.lines) if not doc.in_fence[i] and not doc.in_comment[i]
    )


def check_versioning(root: Path, docs: dict[Path, Doc], report: Report) -> None:
    version = None
    path = root / VERSION_FILE
    if not path.is_file():
        report.add(VERSION_FILE, 1, "VER001", "required file is missing")
    else:
        text = path.read_text(encoding="utf-8").strip()
        if not SEMVER_RE.fullmatch(text):
            report.add(VERSION_FILE, 1, "VER001", f"'{text}' is not a MAJOR.MINOR.PATCH version")
        else:
            version = text
    for name, pattern, where in VERSION_MARKERS:
        path = root / name
        if not path.is_file():
            report.add(name, 1, "VER004", "file with a version marker is missing")
            continue
        doc = docs.get(path.resolve()) or Doc(root, path)
        found = pattern.search(visible_text(doc))
        if found is None:
            report.add(name, 1, "VER004", f"no version found: expected {where} to state the core version")
        elif version is not None and found.group(1) != version:
            report.add(name, 1, "VER002", f"{where} says {found.group(1)} but {VERSION_FILE} is {version}")
    path = root / CHANGELOG
    if not path.is_file():
        report.add(CHANGELOG, 1, "VER003", "required file is missing")
        return
    doc = docs.get(path.resolve()) or Doc(root, path)
    releases: list[tuple[int, str, str, int]] = []  # (line, version, date, body lines)
    visible = [
        (i + 1, line) for i, line in enumerate(doc.lines) if not doc.in_fence[i] and not doc.in_comment[i]
    ]
    heading_lines = [n for n, line in visible if line.startswith("## ")]
    for n, line in visible:
        m = RELEASE_HEADING_RE.match(line)
        if m is None:
            continue
        later = [h for h in heading_lines if h > n]
        end = later[0] if later else len(doc.lines) + 1
        body = [t for k, t in visible if n < k < end and t.strip()]
        releases.append((n, m.group(1), m.group(2), len(body)))
    if not releases:
        report.add(CHANGELOG, 1, "VER003", "no release heading like '## [x.y.z] - YYYY-MM-DD' found")
        return
    previous = None
    for n, ver, date, body_lines in releases:
        if not SEMVER_RE.fullmatch(ver):
            report.add(CHANGELOG, n, "VER005", f"release heading version '{ver}' is not MAJOR.MINOR.PATCH")
            continue
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                raise ValueError(date)
            datetime.date.fromisoformat(date)
        except ValueError:
            report.add(CHANGELOG, n, "VER005", f"release {ver}: date '{date}' is not a valid YYYY-MM-DD date")
        if previous is not None and semver_key(ver) >= semver_key(previous):
            report.add(CHANGELOG, n, "VER005", f"release {ver} must be older than the release above it ({previous})")
        previous = ver
        if body_lines == 0:
            report.add(CHANGELOG, n, "VER006", f"release {ver} has no entries")
    newest = releases[0][1]
    if SEMVER_RE.fullmatch(newest) and version is not None and newest != version:
        report.add(CHANGELOG, releases[0][0], "VER003", f"newest release {newest} does not match {VERSION_FILE} {version}")



DECISION_REQUIREMENTS = [
    ("skills/design-principles.md", "Steps", ["only the owner approves", "ask the owner"]),
    ("skills/design-principles.md", "Template", ["prefer:", "over:"]),
    ("skills/project-goals.md", "Steps", ["every subsystem", "only the owner approves"]),
    ("skills/project-goals.md", "Template", ["overall project", "subsystems", "baseline", "target"]),
    ("skills/empirical-research.md", "Steps", ["design-principles.md", "project-goals.md", "evidence"]),
    ("skills/calibrate-decisions.md", "Steps", ["before seeing the owner's choice", "agents never grant themselves more autonomy"]),
    ("prompts/run-idea.md", "Station 1 — Scope & Plan", ["skills/empirical-research.md", "skills/calibrate-decisions.md"]),
    ("prompts/plan.md", "Steps", ["skills/empirical-research.md"]),
    ("prompts/audit-prose.md", "Prune instructions already enforced by checks", ["scripts/prune_skills.py", "--apply"]),
    ("adapters/template/AGENTS.md", "Project decisions", [".factory/project/design-principles.md", ".factory/project/project-goals.md"]),
    ("adapters/coordinated-projects.md", "Coordinated Projects", ["coordinator project", "specialized projects", "collaborators"]),
]


def check_decisions(root: Path, docs: dict[Path, Doc], report: Report) -> None:
    for name, section, phrases in DECISION_REQUIREMENTS:
        path = root / name
        if not path.is_file():
            report.add(name, 1, "DEC001", "required decision or coordination file is missing")
            continue
        doc = docs.get(path.resolve()) or Doc(root, path)
        body = section_body(doc, section, raw=(section == "Template"))
        if body is None:
            report.add(name, 1, "DEC002", f"missing required section '{section}'")
            continue
        folded = re.sub(r"\s+", " ", re.sub(r"[*`]", "", body)).lower()
        for phrase in phrases:
            if phrase.lower() not in folded:
                report.add(name, 1, "DEC003", f"section '{section}' must state '{phrase}'")


def check_skill_pruning(root: Path, report: Report) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("factory_prune_skills", Path(__file__).with_name("prune_skills.py"))
    if spec is None or spec.loader is None:
        report.add("scripts/prune_skills.py", 1, "PRN001", "cannot load the skill pruning script")
        return
    module = importlib.util.module_from_spec(spec)
    previous = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = previous

    resolved = root.resolve()
    errors: list[str] = []
    paths = [p for p in module.DEFAULT_PATHS if (resolved / p).exists()]
    for doc in module.collect(resolved, paths, errors):
        _lines, removals, _messages = module.scan_file(resolved, doc, errors)
        for start, _end in removals:
            report.add(
                doc.relative_to(resolved).as_posix(), start + 1, "PRN002",
                "instruction is marked as enforced by a check; remove it with scripts/prune_skills.py --apply",
            )
    for error in errors:
        match = re.match(r"(.+?):(\d+): (.*)", error)
        if match:
            report.add(match.group(1), int(match.group(2)), "PRN001", match.group(3))
        else:
            report.add("scripts/prune_skills.py", 1, "PRN001", error)


def run(root: Path) -> Report:
    report = Report()
    docs = {p.resolve(): Doc(root, p) for p in find_markdown(root)}
    for doc in docs.values():
        check_markdown_hygiene(doc, report)
    check_links(root, docs, report)
    check_mistake_log(root, report)
    check_templates(root, docs, report)
    check_template_phrases(root, docs, report)
    check_intake(root, docs, report)
    check_policy(root, docs, report)
    check_shadow_agreement(root, report)
    check_versioning(root, docs, report)
    check_decisions(root, docs, report)
    check_skill_pruning(root, report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--root", default=None, help="repository root (default: parent of scripts/)")
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
    if not root.is_dir():
        print(f"error: root '{root}' is not a directory", file=sys.stderr)
        return 2
    report = run(root)
    if report.errors:
        for err in report.errors:
            print(err)
        print(f"check_docs: FAILED with {len(report.errors)} error(s)")
        return 1
    count = len(find_markdown(root))
    print(f"check_docs: OK ({count} markdown files checked)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
