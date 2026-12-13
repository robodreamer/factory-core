#!/usr/bin/env bash
# Commit identity gate: every commit in a range must have its author AND
# committer email on the repository's allowlist (case-insensitive).
#
# Usage:
#   scripts/check_commit_identity.sh [--range BASE..HEAD] [--repo PATH]
#                                    [--allowed CSV | --config FILE]
#
# Allowlist sources, first match wins:
#   1. --allowed a@example.com,b@example.com
#   2. --config FILE   (reads the allowed_commit_emails field, e.g. from AGENTS.md)
#   3. env ALLOWED_COMMIT_EMAILS (comma or whitespace separated)
#
# Range defaults to HEAD (all commits reachable from HEAD). Use BASE..HEAD in a PR.
# The committer is checked as well as the author because rebase and API merges
# can stamp a different committer than the author.
#
# Exit codes: 0 all commits pass, 1 at least one disallowed identity,
#             2 usage or configuration error (including a missing or empty allowlist).

set -euo pipefail

prog="check_commit_identity"

usage() {
  sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'
}

die() {
  echo "$prog: error: $*" >&2
  exit 2
}

range="HEAD"
repo="."
allowed_arg=""
have_allowed=0
config_file=""

while [ "$#" -gt 0 ]; do
  case "$1" in
    --range)
      [ "$#" -ge 2 ] || die "--range needs a value"
      range="$2"; shift 2 ;;
    --repo)
      [ "$#" -ge 2 ] || die "--repo needs a value"
      repo="$2"; shift 2 ;;
    --allowed)
      [ "$#" -ge 2 ] || die "--allowed needs a value"
      allowed_arg="$2"; have_allowed=1; shift 2 ;;
    --config)
      [ "$#" -ge 2 ] || die "--config needs a value"
      config_file="$2"; shift 2 ;;
    -h|--help)
      usage; exit 0 ;;
    *)
      die "unknown argument '$1' (try --help)" ;;
  esac
done

# Pick the raw allowlist text from the first available source.
raw=""
source_name=""
if [ "$have_allowed" -eq 1 ]; then
  raw="$allowed_arg"; source_name="--allowed"
elif [ -n "$config_file" ]; then
  [ -f "$config_file" ] || die "config file '$config_file' does not exist"
  source_name="--config $config_file"
  # Accept 'allowed_commit_emails: a@x, b@x' with optional list marker, bold or backticks.
  line="$(grep -E -m1 '^[[:space:]]*([-*][[:space:]]+)?[*` ]*allowed_commit_emails[*` ]*[:=]' "$config_file" || true)"
  [ -n "$line" ] || die "no allowed_commit_emails field found in '$config_file'"
  raw="${line#*[:=]}"
elif [ -n "${ALLOWED_COMMIT_EMAILS:-}" ]; then
  raw="$ALLOWED_COMMIT_EMAILS"; source_name="ALLOWED_COMMIT_EMAILS"
else
  die "no allowlist configured: pass --allowed, --config or set ALLOWED_COMMIT_EMAILS"
fi

# Normalize: split on commas/semicolons/whitespace, drop quotes/backticks/asterisks, lowercase.
allowed_list="$(printf '%s\n' "$raw" | tr ',;' '\n\n' | tr -d '`"*'"'" | tr '[:upper:]' '[:lower:]' | tr -s '[:space:]' '\n' | sed '/^$/d')"
[ -n "$allowed_list" ] || die "allowlist from $source_name is empty"

email_re='^[^[:space:]@<>]+@[^[:space:]@<>]+\.[^[:space:]@<>]+$'
while IFS= read -r entry; do
  printf '%s' "$entry" | grep -Eq "$email_re" \
    || die "allowlist entry '$entry' from $source_name is not a valid email (placeholder left in place?)"
done <<EOF
$allowed_list
EOF

git -C "$repo" rev-parse --git-dir >/dev/null 2>&1 || die "'$repo' is not a git repository"

# One line per commit: sha, author email, committer email (raw, no mailmap).
if ! log="$(git -C "$repo" log --no-mailmap --format='%H %ae %ce' "$range" -- 2>&1)"; then
  die "cannot read commit range '$range': $log"
fi

checked=0
failures=0
while IFS=' ' read -r sha author committer; do
  [ -n "$sha" ] || continue
  checked=$((checked + 1))
  for role in author committer; do
    if [ "$role" = "author" ]; then email="$author"; else email="$committer"; fi
    lower="$(printf '%s' "$email" | tr '[:upper:]' '[:lower:]')"
    if ! printf '%s\n' "$allowed_list" | grep -Fxq -- "$lower"; then
      echo "$prog: FAIL $sha $role email '$email' is not in the allowlist" >&2
      failures=$((failures + 1))
    fi
  done
done <<EOF
$log
EOF

if [ "$failures" -gt 0 ]; then
  echo "$prog: FAILED: $failures disallowed identity field(s) across $checked commit(s) in range '$range'" >&2
  exit 1
fi

echo "$prog: OK ($checked commit(s) in range '$range', author and committer on the allowlist)"
