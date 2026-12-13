#!/usr/bin/env python3
"""Deterministic PR shadow review gate for factory-core.

Standard library only. Checks that a pull request carries a structured shadow review
comment (review/checklist.md, section 7) whose verdict does not block the merge:

    python3 scripts/check_shadow_review.py --github --repo OWNER/NAME --pr 12
    python3 scripts/check_shadow_review.py --comments-file comments.json
    python3 scripts/check_shadow_review.py --body-file draft_review.md

Input modes (exactly one):
  --github           list the PR comments through the GitHub API (needs --repo, --pr and a
                     token in the environment variable named by --token-env, default GITHUB_TOKEN)
  --comments-file F  JSON list of issue comments in the GitHub API shape (use "-" for stdin);
                     for example the output of: gh api --paginate repos/OWNER/NAME/issues/12/comments
  --body-file F      one draft shadow review (markdown, "-" for stdin), checked before it is posted

A shadow review comment starts with a level 1 to 3 heading named "Shadow review" (or
"Follow-up shadow review"; a qualifier such as "(reviewer pass)" is allowed) and then has
these fields, written as "**Label:** text" (a list bullet is fine) or as a heading:
  Risk tier, Always-human triggers, Verdict, Findings   (required)
  Suggested gate                                         (optional)

Only comments from trusted authors count (author_association OWNER, MEMBER or COLLABORATOR
by default), so a drive-by commenter cannot satisfy or block the gate. The newest shadow
review comment decides: a follow-up review supersedes earlier ones.

Checks:
  SR001  no shadow review comment from a trusted author
  SR002  required field is missing
  SR003  field is empty or an unedited placeholder
  SR004  Risk tier does not start with a valid tier (low, medium, high, always-human)
  SR005  Risk tier still lists every tier instead of choosing one
  SR006  Risk tier and Always-human triggers contradict each other
  SR007  Verdict is not exactly one of "APPROVE (shadow)" or "CHANGES REQUESTED (shadow)"
  SR008  Verdict is "CHANGES REQUESTED (shadow)": the review blocks the merge
  SR009  the review does not mention the PR head commit (only with --head-sha)

Headings, fields and markers inside fenced code blocks, HTML comments and block quotes
are ignored. Exit codes: 0 clean, 1 the shadow review is missing or blocking, 2 usage or
input error. Every problem is printed as "source: [CODE] message".
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request

import check_evidence_bundle as eb

TIERS = eb.TIERS
REQUIRED_FIELDS = ["Risk tier", "Always-human triggers", "Verdict", "Findings"]
OPTIONAL_FIELDS = ["Suggested gate"]
APPROVE = "APPROVE (shadow)"
CHANGES = "CHANGES REQUESTED (shadow)"
DEFAULT_TRUSTED = ("OWNER", "MEMBER", "COLLABORATOR")
MARKER_LEVELS = (1, 2, 3)
MAX_PAGES = 50

LABEL_PATTERN = r"risk tier|always[- ]human triggers?|verdict|findings|suggested gates?"
FIELD_NAMES = {
    "risk tier": "Risk tier",
    "verdict": "Verdict",
    "findings": "Findings",
}

# "**Label:** text", "**Label**: text" and "Label: text", optionally as a list item.
INLINE_FIELD_RE = re.compile(
    r"^ {0,3}(?:(?:[-*+]|\d+[.)])[ \t]+)?(?:\*\*|__)?[ \t]*(?P<label>" + LABEL_PATTERN + r")[ \t]*"
    r"(?::[ \t]*(?:\*\*|__)?|(?:\*\*|__)[ \t]*:)[ \t]*(?P<rest>.*)$",
    re.IGNORECASE,
)
# A heading that names a field: "### Findings", "### Findings (none blocking)".
HEADING_FIELD_RE = re.compile(r"^(?P<label>" + LABEL_PATTERN + r")\b(?P<rest>.*)$")
# The marker heading, with an optional "follow-up" or "re" prefix and an optional qualifier.
MARKER_RE = re.compile(r"^(?:(?:follow-up|followup|re-?)[ -]?)?shadow review" + eb.QUALIFIER + "$")
QUOTE_RE = re.compile(r"^ {0,3}>")
HEX_RE = re.compile(r"(?<![0-9a-zA-Z])[0-9a-f]{7,40}(?![0-9a-zA-Z])")
NONE_RE = re.compile(r"^(?:none|n/a|na|not applicable|no)\b")
ANGLE_START_RE = re.compile(r"^<[^<>]*>")
LEADING_NOISE_RE = re.compile(r"^[\s*_`'\"(\[]+")


def canonical_label(label: str) -> str:
    key = " ".join(label.lower().replace("-", " ").split())
    if key.startswith("always"):
        return "Always-human triggers"
    if key.startswith("suggested"):
        return "Suggested gate"
    return FIELD_NAMES[key]


def clean(text: str) -> str:
    """Lowercase text without inline-code ticks and emphasis markers, whitespace collapsed."""
    return " ".join(re.sub(r"[*_`]+", "", text).lower().split())


def lead(text: str) -> str:
    """Normalized text without leading quotes, ticks, emphasis or brackets."""
    return clean(LEADING_NOISE_RE.sub("", text))


def parse_review(body: str):
    """Parse one comment body.

    Returns None when the comment is not a shadow review. Otherwise returns
    {"marker_line": int, "fields": {name: (line number, value)}, "text": str}.
    """
    lines = eb.split_lines(body or "")
    kinds = eb.mask_lines(lines)
    marker = None
    for i, line in enumerate(lines):
        if kinds[i] != "text" or QUOTE_RE.match(line):
            continue
        m = eb.HEADING_RE.match(line)
        if m and len(m.group(1)) in MARKER_LEVELS:
            text = eb.norm_heading(eb.COMMENT_RE.sub("", m.group(2)))
            if MARKER_RE.match(text):
                marker = i
                break
    if marker is None:
        return None

    # Field starts after the marker: (line index, canonical name, heading level or 0, first text).
    starts = []
    headings = []
    for i in range(marker + 1, len(lines)):
        if kinds[i] != "text" or QUOTE_RE.match(lines[i]):
            continue
        h = eb.HEADING_RE.match(lines[i])
        if h:
            level = len(h.group(1))
            headings.append((i, level))
            hm = HEADING_FIELD_RE.match(eb.norm_heading(eb.COMMENT_RE.sub("", h.group(2))))
            if hm:
                starts.append((i, canonical_label(hm.group("label")), level, hm.group("rest").strip(" :-\u2013\u2014")))
            continue
        fm = INLINE_FIELD_RE.match(lines[i])
        if fm:
            starts.append((i, canonical_label(fm.group("label")), 0, eb.COMMENT_RE.sub("", fm.group("rest")).strip()))

    fields: dict[str, tuple[int, str]] = {}
    for idx, (i, name, level, first) in enumerate(starts):
        if name in fields:
            continue
        end = len(lines)
        for j, lvl in headings:
            if j > i and (level == 0 or lvl <= level):
                end = min(end, j)
                break
        for j, _, _, _ in starts[idx + 1:]:
            end = min(end, j)
            break
        parts = [first]
        for k in range(i + 1, end):
            if kinds[k] == "comment":
                continue
            parts.append(eb.COMMENT_RE.sub("", lines[k]) if kinds[k] == "text" else lines[k])
        fields[name] = (i + 1, "\n".join(parts).strip())
    return {"marker_line": marker + 1, "fields": fields, "text": "\n".join(lines[marker:])}


def is_placeholder(value: str) -> bool:
    """True for an unedited template value: a bare placeholder, or text that starts with <angle brackets>."""
    flat = eb.norm_words(value)
    return bool(eb.BARE_PLACEHOLDER_RE.match(flat) or ANGLE_START_RE.match(flat))


def validate_review(review: dict, source: str, head_sha: str = "") -> tuple[list[str], dict]:
    """Return (errors, summary) for one parsed shadow review."""
    errors: list[str] = []
    fields = review["fields"]
    summary = {"tier": None, "verdict": None}
    ok = {}
    for name in REQUIRED_FIELDS:
        if name not in fields:
            errors.append(f"{source}: [SR002] missing required field '{name}': add a '**{name}:**' line")
            continue
        line, value = fields[name]
        if not value:
            errors.append(f"{source}:{line}: [SR003] field '{name}' is empty")
        elif is_placeholder(value):
            errors.append(f"{source}:{line}: [SR003] field '{name}' is an unedited placeholder: replace it with real content")
        else:
            ok[name] = (line, value)

    tier = None
    if "Risk tier" in ok:
        line, value = ok["Risk tier"]
        flat = lead(value)
        named = {t.lower().replace(" ", "-") for t in eb.TIER_RE.findall(flat)}
        if len(named) == len(TIERS):
            errors.append(
                f"{source}:{line}: [SR005] field 'Risk tier' still lists every tier: "
                f"choose one of {', '.join(TIERS)} and say why"
            )
        else:
            m = re.match(r"(low|medium|high|always[- ]human)(?![\w-])", flat)
            if m:
                tier = m.group(1).replace(" ", "-")
                summary["tier"] = tier
            else:
                errors.append(
                    f"{source}:{line}: [SR004] field 'Risk tier' must start with one of {', '.join(TIERS)}"
                )

    if tier is not None and "Always-human triggers" in ok:
        line, value = ok["Always-human triggers"]
        none_like = bool(NONE_RE.match(lead(value)))
        if tier == "always-human" and none_like:
            errors.append(
                f"{source}:{line}: [SR006] Risk tier is always-human but 'Always-human triggers' says none: "
                "name the trigger"
            )
        elif tier != "always-human" and not none_like:
            errors.append(
                f"{source}:{line}: [SR006] 'Always-human triggers' lists a trigger but Risk tier is {tier}: "
                "a PR that touches an always-human path is always-human (or write 'none')"
            )

    if "Verdict" in ok:
        line, value = ok["Verdict"]
        flat = clean(value)
        approve, changes = APPROVE.lower(), CHANGES.lower()
        has_a, has_c = approve in flat, changes in flat
        if has_a == has_c or not (flat.startswith(approve) or flat.startswith(changes)):
            errors.append(
                f"{source}:{line}: [SR007] field 'Verdict' must start with exactly one of "
                f"'{APPROVE}' or '{CHANGES}'"
            )
        elif has_c:
            summary["verdict"] = CHANGES
            errors.append(
                f"{source}:{line}: [SR008] the shadow review requests changes: fix them and post a "
                "follow-up shadow review with an approving verdict"
            )
        else:
            summary["verdict"] = APPROVE

    if head_sha:
        short = head_sha.lower()
        mentioned = [t for t in HEX_RE.findall(review["text"].lower()) if short.startswith(t) or t.startswith(short)]
        if not mentioned:
            errors.append(
                f"{source}: [SR009] the shadow review does not mention the PR head commit {short[:7]}: "
                "post a follow-up review of the latest commit"
            )
    return errors, summary


def comment_source(comment: dict, index: int) -> str:
    return str(comment.get("html_url") or f"comment #{comment.get('id', index + 1)}")


def check_comments(comments, source: str, trusted=DEFAULT_TRUSTED, head_sha: str = ""):
    """Return (errors, info) for a PR's comments. The newest trusted shadow review decides."""
    trusted_set = {t.strip().upper() for t in trusted if t.strip()}
    candidates = []
    ignored = 0
    for index, comment in enumerate(comments):
        if not isinstance(comment, dict):
            continue
        review = parse_review(comment.get("body") or "")
        if review is None:
            continue
        if str(comment.get("author_association") or "").upper() not in trusted_set:
            ignored += 1
            continue
        candidates.append((str(comment.get("created_at") or ""), index, comment, review))
    if not candidates:
        hint = ""
        if ignored:
            hint = f" ({ignored} shadow review comment(s) from authors outside {', '.join(sorted(trusted_set))} ignored)"
        return [
            f"{source}: [SR001] no shadow review comment found{hint}: post one with a "
            "'## Shadow review' heading (see review/checklist.md, section 7)"
        ], {"comments": len(comments), "candidates": 0}
    candidates.sort(key=lambda c: (c[0], c[1]))
    _, index, comment, review = candidates[-1]
    where = comment_source(comment, index)
    errors, summary = validate_review(review, where, head_sha)
    summary.update({"comments": len(comments), "candidates": len(candidates), "url": where})
    return errors, summary


def parse_comments_json(text: str, label: str) -> list:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise SystemExit(f"error: {label} is not valid JSON: {exc}") from exc
    if isinstance(data, dict) and isinstance(data.get("comments"), list):
        data = data["comments"]
    if not isinstance(data, list):
        raise SystemExit(f"error: {label} must be a JSON list of comments")
    if data and isinstance(data[0], list):
        # "gh api --paginate --slurp" wraps each page in its own list.
        data = [item for page in data for item in page]
    return data


def fetch_comments(repo: str, pr: str, token: str, api_url: str, timeout: int = 30) -> list:
    """List all issue comments of a pull request through the GitHub API (paginated)."""
    comments: list = []
    for page in range(1, MAX_PAGES + 1):
        url = f"{api_url.rstrip('/')}/repos/{repo}/issues/{pr}/comments?per_page=100&page={page}"
        request = urllib.request.Request(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "factory-core-check-shadow-review",
            },
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                batch = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"error: GitHub API returned HTTP {exc.code} for {repo}#{pr} comments") from exc
        except (urllib.error.URLError, OSError, ValueError) as exc:
            raise SystemExit(f"error: cannot list comments of {repo}#{pr}: {exc}") from exc
        if not isinstance(batch, list):
            raise SystemExit("error: unexpected GitHub API response (expected a list of comments)")
        comments.extend(batch)
        if len(batch) < 100:
            break
    return comments


def read_text(path: str, label: str) -> str:
    if path == "-":
        return sys.stdin.read()
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except (OSError, UnicodeDecodeError) as exc:
        raise SystemExit(f"error: cannot read '{path}': {exc}") from exc


def load(args: argparse.Namespace):
    """Return (comments, source label) for the chosen input mode."""
    if args.comments_file is not None:
        label = "stdin" if args.comments_file == "-" else args.comments_file
        return parse_comments_json(read_text(args.comments_file, "comments"), label), label
    if args.body_file is not None:
        label = "stdin" if args.body_file == "-" else args.body_file
        body = read_text(args.body_file, "body")
        return [{"body": body, "author_association": "OWNER", "html_url": label}], label
    if not args.repo or not args.pr:
        raise SystemExit("error: --github needs --repo OWNER/NAME and --pr NUMBER")
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", args.repo) or not re.fullmatch(r"\d+", args.pr):
        raise SystemExit("error: --repo must look like OWNER/NAME and --pr must be a number")
    token = os.environ.get(args.token_env, "")
    if not token:
        raise SystemExit(f"error: environment variable '{args.token_env}' is not set or empty")
    api_url = os.environ.get("GITHUB_API_URL") or "https://api.github.com"
    return fetch_comments(args.repo, args.pr, token, api_url), f"{args.repo}#{args.pr}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--github", action="store_true", help="list the PR comments through the GitHub API")
    mode.add_argument("--comments-file", metavar="FILE", help="JSON list of PR comments ('-' for stdin)")
    mode.add_argument("--body-file", metavar="FILE", help="one draft shadow review in markdown ('-' for stdin)")
    parser.add_argument("--repo", help="OWNER/NAME, with --github")
    parser.add_argument("--pr", help="pull request number, with --github")
    parser.add_argument("--token-env", default="GITHUB_TOKEN", metavar="VAR", help="environment variable that holds the API token")
    parser.add_argument(
        "--trusted-associations",
        default="",
        help="comma separated author_association values whose comments count (default: " + ",".join(DEFAULT_TRUSTED) + ")",
    )
    parser.add_argument("--head-sha", default="", help="require the review to mention this PR head commit (empty: off)")
    args = parser.parse_args(argv)
    trusted = [t for t in args.trusted_associations.split(",") if t.strip()] or list(DEFAULT_TRUSTED)
    head = args.head_sha.strip()
    if head and not re.fullmatch(r"[0-9a-fA-F]{7,40}", head):
        print("error: --head-sha must be 7 to 40 hex characters", file=sys.stderr)
        return 2
    try:
        comments, label = load(args)
    except SystemExit as exc:
        if isinstance(exc.code, str):
            print(exc.code, file=sys.stderr)
            return 2
        raise
    errors, info = check_comments(comments, label, trusted, head)
    if errors:
        for err in errors:
            print(err)
        print(f"check_shadow_review: FAILED with {len(errors)} error(s)")
        return 1
    print(
        f"check_shadow_review: OK (risk tier {info['tier']}, verdict {info['verdict']}, "
        f"{info['url']}; {info['candidates']} shadow review comment(s), newest one checked)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
