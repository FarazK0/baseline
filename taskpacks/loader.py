"""Task pack loader.

Reads a pack directory and returns a TaskPack with all tasks parsed.

A pack directory contains:
  pack.yaml          — manifest: name, version, domain
  <task-id>.yaml     — one file per task (any other .yaml file)

Usage:
    from taskpacks.loader import load_pack
    pack = load_pack("taskpacks/coding")
"""

from __future__ import annotations

from pathlib import Path

import yaml

from taskpacks.schema import Difficulty, Oracle, Role, Task, TaskPack, Tier


def load_pack(pack_dir: str | Path) -> TaskPack:
    """Parse a pack directory into a TaskPack.

    Raises FileNotFoundError if pack.yaml is missing.
    Raises ValueError if a task file is malformed.
    """
    root = Path(pack_dir)
    manifest = _load_yaml(root / "pack.yaml")
    pack = TaskPack(
        name=manifest["name"],
        version=manifest["version"],
        domain=manifest["domain"],
    )
    for path in sorted(root.glob("*.yaml")):
        if path.name == "pack.yaml":
            continue
        pack.tasks.append(_parse_task(path))
    return pack


def _parse_task(path: Path) -> Task:
    data = _load_yaml(path)
    try:
        d = data["difficulty"]
        o = data["oracle"]
        return Task(
            id=data["id"],
            pack=data["pack"],
            spec=data["spec"].strip(),
            oracle=Oracle(
                kind=o.get("kind", "command"),
                command=o["command"],
                timeout_s=o.get("timeout_s", 300),
            ),
            difficulty=Difficulty(
                tier=Tier(d["tier"]),
                ref_diff_lines=d["ref_diff_lines"],
                files_touched=d["files_touched"],
                num_tests=d["num_tests"],
                needs_tool_use=d["needs_tool_use"],
                ref_solution_complexity=d.get("ref_solution_complexity"),
            ),
            roles=[Role(r) for r in data.get("roles", [])],
            setup=data.get("setup", {}),
        )
    except KeyError as e:
        raise ValueError(f"{path}: missing required field {e}") from e


def _load_yaml(path: Path) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)
