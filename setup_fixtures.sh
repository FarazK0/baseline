#!/usr/bin/env bash
# Initialise git repos inside each fixture directory.
# Run this once after cloning OpenEnvelope, or after adding a new fixture.
# The evaluation runner copies these repos and uses `git diff HEAD` to capture
# what the agent changed — so each fixture needs its own git history.

set -e

FIXTURES_DIR="$(cd "$(dirname "$0")/fixtures" && pwd)"

for dir in "$FIXTURES_DIR"/*/; do
    [ -d "$dir" ] || continue
    if [ -d "$dir/.git" ]; then
        echo "skip  $dir  (already initialised)"
        continue
    fi
    echo "init  $dir"
    git -C "$dir" init -q
    git -C "$dir" add -A
    git -C "$dir" commit -q -m "base state"
done

echo "done"
