#!/usr/bin/env python3
"""Find and optionally remove instructions already enforced by mechanical checks.

Standard library only; this file can be copied into an adopting repository.

Mark a fully covered instruction by putting an annotation on the line directly
above it:

    <!-- enforced-by: tests/test_layers.py -->
    - Keep the user interface from importing the storage layer.

Separate several checks with commas. The annotation covers one paragraph or one
list item (including its indented continuation lines). Mark only instructions
whose entire content is enforced by active checks that have been shown to fail.

The default run reports annotated instructions and, for manual review, lines
that mention an existing check file. --apply removes only annotated instructions.
It never removes anything based on a heuristic match.

Exit codes: 0 success, 1 annotated instructions remain with --check, 2 invalid
annotation or usage error (nothing is written).
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

DEFAULT_PATHS = ["AGENTS.md", "intake.md", "prompts", "skills", "review", "adapters"]
ANNOTATION_RE = re.compile(r"^\s*<!--\s*enforced-by:(.*?)\s*-->\s*$")
ANNOTATION_START_RE = re.compile(r"^\s*<!--\s*enforced-by\b")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
LIST_RE = re.compile(r"^(\s*)(?:[-*+]|\d+[.)])\s+")
HEADING_RE = re.compile(r"^\s*#{1,6}(?:\s|$)")
CODE_RE = re.compile(r"`([^`\n]+)`")


def read_lines(path: Path) -> list[str]:
    text = path.read_bytes().decode("utf-8")
    parts = text.split("\n")
    lines = [part + "\n" for part in parts[:-1]]
    if parts[-1]:
        lines.append(parts[-1])
    return lines


def inside(root: Path, path: Path) -> bool:
    try:
        path.resolve().relative_to(root)
        return True
    except ValueError:
        return False


def fence_flags(lines: list[str]) -> list[bool]:
    flags: list[bool] = []
    fence = ""
    for line in lines:
        m = FENCE_RE.match(line.rstrip("\r\n"))
        if not fence:
            if m:
                fence = m.group(1)
                flags.append(True)
            else:
                flags.append(False)
        else:
            flags.append(True)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                fence = ""
    return flags


def indent(line: str) -> int:
    return len(line) - len(line.lstrip(" \t"))


def block_end(lines: list[str], flags: list[bool], start: int) -> int:
    first = lines[start].rstrip("\r\n")
    item = LIST_RE.match(first)
    end = start + 1
    while end < len(lines):
        line = lines[end].rstrip("\r\n")
        if not line.strip() or flags[end] or HEADING_RE.match(line) or ANNOTATION_START_RE.match(line):
            break
        if item:
            if indent(line) <= indent(first):
                break
        elif LIST_RE.match(line):
            break
        end += 1
    return end


def referenced_checks(root: Path, line: str, doc: Path) -> list[str]:
    found: list[str] = []
    for code in CODE_RE.findall(line):
        for token in code.split():
            token = token.strip(".,;:()[]")
            if not token or token.startswith("/") or "://" in token:
                continue
            p = Path(token)
            base = p.name
            looks_like_check = (
                base.startswith(("check_", "test_", "lint"))
                or ".test." in base
                or base.endswith("_test.py")
                or "tests" in p.parts
                or token.startswith(".github/workflows/")
            )
            if not looks_like_check:
                continue
            for candidate in (root / p, doc.parent / p):
                if inside(root, candidate) and candidate.is_file():
                    name = candidate.resolve().relative_to(root).as_posix()
                    if name not in found:
                        found.append(name)
                    break
    return found


def collect(root: Path, paths: list[str], errors: list[str]) -> list[Path]:
    files: list[Path] = []

    def add(path: Path) -> None:
        if not inside(root, path):
            errors.append(f"{path}: path is outside the root")
            return
        if path.is_symlink():
            errors.append(f"{path}: symbolic links are not supported")
            return
        resolved = path.resolve()
        if resolved not in files:
            files.append(resolved)

    for raw in paths:
        path = root / raw
        if Path(raw).is_absolute() or not inside(root, path):
            errors.append(f"{raw}: use a relative path inside the root")
            continue
        if path.is_dir() and not path.is_symlink():
            for dirpath, dirnames, filenames in os.walk(path):
                dirnames[:] = sorted(d for d in dirnames if d not in {".git", "node_modules", "__pycache__"})
                for name in sorted(filenames):
                    if name.endswith(".md"):
                        add(Path(dirpath) / name)
        elif path.is_file() and path.suffix == ".md":
            add(path)
        else:
            errors.append(f"{raw}: not a Markdown file or directory")
    return files


def scan_file(root: Path, doc: Path, errors: list[str]):
    name = doc.relative_to(root).as_posix()
    lines = read_lines(doc)
    flags = fence_flags(lines)
    removals: list[tuple[int, int]] = []
    messages: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip("\r\n")
        if flags[i]:
            i += 1
            continue
        if ANNOTATION_START_RE.match(line):
            where = f"{name}:{i + 1}"
            m = ANNOTATION_RE.match(line)
            if not m:
                errors.append(f"{where}: malformed enforced-by annotation")
                i += 1
                continue
            checks = [c.strip() for c in m.group(1).split(",")]
            for check in checks:
                p = root / check
                if not check or Path(check).is_absolute() or ".." in Path(check).parts or not inside(root, p):
                    errors.append(f"{where}: check must be a relative path inside the root: '{check}'")
                elif not p.is_file():
                    errors.append(f"{where}: enforcing check does not exist: '{check}'")
                elif p.resolve() == doc:
                    errors.append(f"{where}: an instruction file cannot enforce itself: '{check}'")
            start = i + 1
            if start >= len(lines):
                errors.append(f"{where}: annotation is not directly followed by an instruction")
                break
            first = lines[start].rstrip("\r\n")
            if (
                not first.strip()
                or flags[start]
                or HEADING_RE.match(first)
                or first.lstrip().startswith(("<!--", "|"))
            ):
                errors.append(f"{where}: annotation is not directly followed by an instruction")
                i += 1
                continue
            end = block_end(lines, flags, start)
            # Do not leave an indented continuation behind after a blank line.
            if end + 1 < len(lines) and not lines[end].strip() and lines[end + 1].strip():
                following = lines[end + 1].rstrip("\r\n")
                if indent(following) > indent(first):
                    errors.append(f"{where}: instruction continues after a blank line; simplify the instruction first")
            messages.append(f"{where}: PRUNABLE (enforced by {', '.join(checks)}): {first.strip()}")
            removals.append((i, end))
            i = end
            continue
        checks = referenced_checks(root, line, doc)
        if checks:
            messages.append(
                f"{name}:{i + 1}: REVIEW (mentions {', '.join(checks)}; never removed automatically): {line.strip()}"
            )
        i += 1
    return lines, removals, messages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="*", help="Markdown files or directories relative to --root")
    parser.add_argument("--root", default=None, help="repository root (default: parent of scripts/)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="remove annotated instructions for review in a pull request")
    mode.add_argument("--check", action="store_true", help="exit 1 if annotated instructions remain")
    parser.add_argument("--annotated-only", action="store_true", help="hide heuristic manual-review suggestions")
    args = parser.parse_args(argv)

    root = (Path(args.root) if args.root else Path(__file__).resolve().parent.parent).resolve()
    if not root.is_dir():
        print(f"error: root '{root}' is not a directory", file=sys.stderr)
        return 2
    paths = args.paths or [p for p in DEFAULT_PATHS if (root / p).exists()]
    errors: list[str] = []
    files = collect(root, paths, errors)
    scanned = []
    for doc in files:
        try:
            scanned.append((doc, *scan_file(root, doc, errors)))
        except (OSError, UnicodeError) as exc:
            errors.append(f"{doc.relative_to(root).as_posix()}: {exc}")

    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        print(f"prune_skills: FAILED with {len(errors)} error(s); no files changed", file=sys.stderr)
        return 2

    count = 0
    reviews = 0
    for doc, lines, removals, messages in scanned:
        for message in messages:
            if ": REVIEW (" in message:
                reviews += 1
                if args.annotated_only:
                    continue
            print(message)
        count += len(removals)
        if args.apply and removals:
            deleted = set()
            for start, end in removals:
                deleted.update(range(start, end))
            kept: list[str] = []
            for idx, line in enumerate(lines):
                if idx in deleted:
                    continue
                # Close the gap left between two blank lines.
                if idx > 0 and (idx - 1) in deleted and not line.strip() and (not kept or not kept[-1].strip()):
                    continue
                kept.append(line)
            doc.write_bytes("".join(kept).encode("utf-8"))

    action = "removed" if args.apply else "found"
    print(f"prune_skills: {action} {count} annotated instruction(s); {reviews} line(s) for manual review")
    return 1 if args.check and count else 0


if __name__ == "__main__":
    sys.exit(main())
