#!/usr/bin/env bash
# Initialise git repos inside each fixture directory.
# Run this once after cloning OpenEnvelope, or after adding a new fixture.
# The evaluation runner copies these repos and uses `git diff HEAD` to capture
# what the agent changed — so each fixture needs its own git history.

set -e

FIXTURES_DIR="$(cd "$(dirname "$0")/fixtures" && pwd)"

for dir in "$FIXTURES_DIR"/*/; do
    [ -d "$dir" ] || continue
    if git -C "$dir" rev-parse HEAD >/dev/null 2>&1; then
        echo "skip  $dir  (already initialised)"
        continue
    fi
    echo "init  $dir"
    git -C "$dir" init -q
    git -C "$dir" -c user.email="openenvelope@local" -c user.name="OpenEnvelope" add -A
    git -C "$dir" -c user.email="openenvelope@local" -c user.name="OpenEnvelope" commit -q -m "base state"
done

echo "done"
