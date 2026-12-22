#!/usr/bin/env bash
# Commit everything new in data-branch/ and push it. Used by both data jobs.
set -euo pipefail
cd data-branch
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -A
if git diff --cached --quiet; then
  echo "Nothing new to save"
  exit 0
fi
git commit -m "$1"
# The other job may have pushed in the meantime: put our commit on top, try again.
for _ in 1 2 3; do
  git pull --rebase && git push && exit 0
  sleep 5
done
exit 1
