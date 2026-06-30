#!/usr/bin/env python3
"""
PostToolUse hook: rewrite the top of status.md after every Edit or Write.
Skips edits to status.md itself to avoid recursion.
"""
import json
import os
import sys
from datetime import datetime

HEADER = "# Status Log\n\n_Auto-updated after every code edit. Most recent first. Capped at 2000 words._\n\n"
SEP = "\n---\n"
WORD_LIMIT = 2000


def main():
    try:
        data = json.load(sys.stdin)
    except Exception:
        sys.exit(0)

    tool_name = data.get("tool_name", "")
    if tool_name not in ("Edit", "Write"):
        sys.exit(0)

    tool_input = data.get("tool_input", {})
    file_path = tool_input.get("file_path", "")

    if not file_path or file_path.endswith("status.md"):
        sys.exit(0)

    project_root = os.getcwd()
    status_path = os.path.join(project_root, "status.md")

    try:
        rel_path = os.path.relpath(file_path, project_root)
    except ValueError:
        rel_path = file_path

    ts = datetime.now().strftime("%Y-%m-%d %H:%M")

    if tool_name == "Edit":
        old = tool_input.get("old_string", "")
        new = tool_input.get("new_string", "")
        old_n = old.count("\n") + 1 if old.strip() else 0
        new_n = new.count("\n") + 1 if new.strip() else 0
        preview_lines = new.strip().split("\n")[:4]
        preview = "\n".join(preview_lines)
        if new.strip().count("\n") >= 4:
            preview += "\n..."
        entry = (
            f"### {ts} · Edit `{rel_path}`\n"
            f"Replaced {old_n}L with {new_n}L\n\n"
            f"```\n{preview}\n```\n"
        )
    else:
        content = tool_input.get("content", "")
        n = content.count("\n") + 1
        preview_lines = content.strip().split("\n")[:4]
        preview = "\n".join(preview_lines)
        if content.strip().count("\n") >= 4:
            preview += "\n..."
        entry = (
            f"### {ts} · Write `{rel_path}`\n"
            f"Wrote {n} lines\n\n"
            f"```\n{preview}\n```\n"
        )

    try:
        with open(status_path) as f:
            text = f.read()
        body = text[len(HEADER):] if text.startswith(HEADER) else text
        entries = [e for e in body.split(SEP) if e.strip()]
    except FileNotFoundError:
        entries = []

    entries.insert(0, entry)

    # Trim oldest entries to stay under word limit
    while len(entries) > 1:
        candidate = HEADER + SEP.join(entries)
        if len(candidate.split()) <= WORD_LIMIT:
            break
        entries.pop()

    with open(status_path, "w") as f:
        f.write(HEADER + SEP.join(entries))


if __name__ == "__main__":
    main()
