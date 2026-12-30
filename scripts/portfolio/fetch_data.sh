#!/usr/bin/env bash
# Fetch the numbers behind the portfolio page into a data directory.
#
# Usage: fetch_data.sh <out-dir>
# Needs: gh (authenticated with GH_TOKEN), jq.
# By default it lists every repository the token's user owns. Set REPOS to a
# space-separated list of names to fetch only those (owner from OWNER).
# Only metadata is read: repo settings, language byte counts, commit dates,
# and PR and release counts. No file contents are downloaded.
set -euo pipefail

OUT=${1:?usage: fetch_data.sh <out-dir>}
OWNER=${OWNER:-vijaybpanangi}
mkdir -p "$OUT"

# Number of the last page for a list endpoint fetched with per_page=1,
# which is the item count. Falls back to the length of the first page.
count() {
  local n
  n=$(gh api -i "$1" 2>/dev/null | tr -d '\r' | grep -i '^link:' | grep -o 'page=[0-9]*>; rel="last"' | grep -o '[0-9]*' | head -1 || true)
  if [ -z "$n" ]; then n=$(gh api "$1" --jq 'length' 2>/dev/null || echo 0); fi
  echo "${n:-0}"
}

if [ -n "${REPOS:-}" ]; then
  names=$REPOS
else
  names=$(gh api "user/repos?affiliation=owner&per_page=100" --jq '.[] | select(.fork | not) | .name')
fi

for name in $names; do
  api="repos/$OWNER/$name"
  gh api "$api" > "$OUT/$name.repo.json"
  gh api "$api/languages" > "$OUT/$name.lang.json"
  commits=$(count "$api/commits?per_page=1")
  prs=$(count "$api/pulls?state=all&per_page=1")
  releases=$(count "$api/releases?per_page=1")
  latest=$(gh api "$api/releases?per_page=1" --jq '.[0].tag_name // ""' 2>/dev/null || true)
  : > "$OUT/$name.dates"
  pages=$(( (commits + 99) / 100 ))
  for ((p = 1; p <= pages; p++)); do
    gh api "$api/commits?per_page=100&page=$p" --jq '.[].commit.author.date' >> "$OUT/$name.dates"
  done
  jq -n --argjson c "$commits" --argjson p "$prs" --argjson r "$releases" --arg l "$latest" \
    '{commits: $c, prs: $p, releases: $r, latest_release: $l}' > "$OUT/$name.extra.json"
  echo "$name: $commits commits, $prs PRs, $releases releases"
done
