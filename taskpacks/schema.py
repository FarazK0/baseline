"""Task-pack format.

A task pack is a versioned set of tasks for one capability domain (coding,
first). Each task carries an oracle that decides pass or fail objectively, and
structural difficulty fields that need no model in the loop.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Tier(str, Enum):
    BOILERPLATE = "boilerplate"
    STANDARD = "standard"
    COMPLEX = "complex"


class Role(str, Enum):
    FRONTEND      = "frontend"
    BACKEND       = "backend"
    MIDDLEWARE    = "middleware"
    DEVOPS        = "devops"
    SYSTEM_DESIGN = "system_design"
    PLANNING      = "planning"


@dataclass
class Difficulty:
    """v1 difficulty: structural proxies computed from the task itself, plus a
    coarse human tier. No model judges difficulty. v2 will fit difficulty from
    the commons with item response theory and can override `tier`."""
    tier: Tier
    ref_diff_lines: int            # lines changed in the reference solution
    files_touched: int
    num_tests: int
    needs_tool_use: bool
    ref_solution_complexity: Optional[int] = None  # e.g. cyclomatic complexity


@dataclass
class Oracle:
    """How success is decided. For coding, run a command in the worker's repo
    checkout; exit code 0 means pass. This is the ground truth that lets the
    platform skip judge models and the circularity they bring."""
    kind: str = "command"          # "command" for now; room for others later
    command: str = "pytest -q"     # run inside the produced repo state
    timeout_s: int = 300


@dataclass
class Task:
    id: str                        # stable, versioned, e.g. "coding/flask-route-001"
    pack: str
    spec: str                      # the instruction given to the worker
    oracle: Oracle
    difficulty: Difficulty
    roles: list = field(default_factory=list)   # list[Role] — domain categories; a task may span several
    setup: dict = field(default_factory=dict)   # repo URL, base commit, fixtures


@dataclass
class TaskPack:
    name: str                      # e.g. "coding"
    version: str                   # bump on any task change; profiles pin this
    domain: str                    # "coding", later "assistant", "rag", ...
    tasks: list[Task] = field(default_factory=list)
