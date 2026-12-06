#!/usr/bin/env bash
# Copy each translate job's own output (art/ch-N/...) onto the latest main, rebuild chapters, commit, push.
# Usage: pipeline/collect.sh "<result>"
set -e
SLUG=$(jq -r .slug queue/current.json)
mkdir -p status "books/$SLUG/work" "books/$SLUG/en"
for d in art/ch-*; do
  n=$(printf %02d "${d##*-}")
  for f in "work/chapter-$n.json" "en/chapter-$n.txt"; do
    [ -f "$d/books/$SLUG/$f" ] && cp "$d/books/$SLUG/$f" "books/$SLUG/$f"
  done
done
{
  echo "# Translate run $(date -u +%F' '%H:%M) UTC — $SLUG"
  echo "result: $1"
  for f in art/ch-*/logs/*.log; do echo; echo "## $(basename $f)"; echo '```'; head -n 3 "$f"; echo '...'; tail -n 25 "$f"; echo '```'; done
} > status/last-run.md
python pipeline/assemble.py
git config user.name "shared-chapter-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add books status
git commit -m "Translation run: $SLUG" || exit 0
for i in 1 2 3 4; do
  git pull --rebase -X theirs && git push && exit 0
  sleep $((i * 10))
done
exit 1
