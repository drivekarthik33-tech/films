#!/usr/bin/env bash
# Waits for the render workflow to commit its results ("[render] ...") to this branch, then pulls.
#   bash pipeline/wait_for_render.sh [max_seconds=540]
# Exit 0: results pulled. Exit 3: still running, call again. Keep max_seconds under the shell tool's limit.
set -u
max=${1:-540}
branch=$(git rev-parse --abbrev-ref HEAD)
start=$(date +%s)
while :; do
  git fetch -q origin "$branch" 2>/dev/null
  if git log --format=%s "HEAD..origin/$branch" 2>/dev/null | grep -q '^\[render\]'; then
    git pull -q --rebase origin "$branch" && git log -1 --format='pulled: %h %s' && exit 0
  fi
  [ $(( $(date +%s) - start )) -ge "$max" ] && { echo "render still running (no [render] commit yet)"; exit 3; }
  sleep 30
done
