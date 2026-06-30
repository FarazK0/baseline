"""AssistedAdapter — for IDE tools that cannot be scripted (Cursor, Copilot, Windsurf…).

Instead of driving the agent programmatically, this adapter:
  1. Sets up an isolated checkout of the task fixture.
  2. Writes the task spec into every file each tool reads automatically.
  3. Prints the checkout path so the user can open it in their IDE.
  4. Polls the oracle every few seconds until the tests pass (or it times out).

Wallclock, pass/fail, and the diff are all captured automatically.
Energy, tokens, and cost are structurally unavailable — they stay None,
which the transparency boundary already accounts for.
"""

from __future__ import annotations

import re
import shlex
import subprocess
import time
from pathlib import Path

from adapters.base import RunRecord, WorkerAdapter, WorkerSpec
from adapters.glass_box import _capture_diff, _checkout

# How often to re-run the oracle while waiting.
DEFAULT_POLL_INTERVAL_S = 3.0
# How long to wait before giving up on a single task.
DEFAULT_TIMEOUT_S = 1800.0  # 30 minutes


class AssistedAdapter(WorkerAdapter):
    """Adapter for IDE tools. Sets up the task, then waits for the human + tool to finish."""

    def __init__(
        self,
        spec: WorkerSpec,
        poll_interval_s: float = DEFAULT_POLL_INTERVAL_S,
        timeout_s: float = DEFAULT_TIMEOUT_S,
    ):
        super().__init__(spec)
        self.poll_interval_s = poll_interval_s
        self.timeout_s = timeout_s

    def run(self, task) -> RunRecord:
        workdir = _checkout(task)
        _write_task_files(task.spec, workdir)
        _print_task_header(task, workdir, self.spec.agent)

        start = time.perf_counter()
        _poll_until_pass(task, workdir, self.timeout_s, self.poll_interval_s)
        wall = time.perf_counter() - start

        print()  # newline after the last polling status line
        diff = _capture_diff(workdir)

        return RunRecord(
            task_id=task.id,
            worker=self.spec.name,
            output=diff,
            artifacts={"repo_path": workdir},
            wallclock_s=wall,
        )


# ── Task file writers ─────────────────────────────────────────────────────────


def _write_task_files(spec: str, workdir: str) -> None:
    """Write the task spec into every location an IDE tool might read."""
    root = Path(workdir)
    block = f"# OpenEnvelope Task\n\n{spec}\n"

    # Universal fallback — any tool or human can read this.
    (root / "TASK.md").write_text(block)

    # Cursor — legacy single-file format (widely supported).
    _prepend(root / ".cursorrules", block + "\n---\n\n")

    # Cursor — new rules-directory format.
    rules_dir = root / ".cursor" / "rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    (rules_dir / "oe-task.mdc").write_text(
        f"---\ndescription: OpenEnvelope evaluation task\nglobs: \"**/*\"\n---\n\n{spec}\n"
    )

    # GitHub Copilot.
    gh = root / ".github"
    gh.mkdir(exist_ok=True)
    _prepend(gh / "copilot-instructions.md", block + "\n---\n\n")

    # Windsurf.
    _prepend(root / ".windsurfrules", block + "\n---\n\n")

    # Claude Code — prepend so it appears before any existing project context.
    _prepend(root / "CLAUDE.md", block + "\n---\n\n")


def _prepend(path: Path, content: str) -> None:
    existing = path.read_text() if path.exists() else ""
    path.write_text(content + existing)


# ── Oracle polling ────────────────────────────────────────────────────────────


def _poll_until_pass(task, workdir: str, timeout_s: float, interval_s: float) -> bool:
    """Poll the oracle every interval_s seconds. Returns True on first pass."""
    t0 = time.monotonic()

    while True:
        elapsed = time.monotonic() - t0
        if elapsed >= timeout_s:
            return False

        try:
            result = subprocess.run(
                shlex.split(task.oracle.command),
                cwd=workdir,
                capture_output=True,
                timeout=min(task.oracle.timeout_s, 30),
            )
            output = result.stdout.decode(errors="replace") + result.stderr.decode(errors="replace")

            if result.returncode == 0:
                print(f"  [{_fmt(elapsed)}]  PASS ✓")
                return True

            hint = _failure_hint(output)
            print(f"  [{_fmt(elapsed)}]  {hint}    ", end="\r", flush=True)

        except subprocess.TimeoutExpired:
            print(f"  [{_fmt(elapsed)}]  oracle timed out    ", end="\r", flush=True)
        except KeyboardInterrupt:
            print("\n  Interrupted.")
            return False

        time.sleep(interval_s)


def _failure_hint(output: str) -> str:
    m = re.search(r"(\d+) failed", output)
    return f"{m.group(1)} tests failing" if m else "tests failing"


def _fmt(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}"


# ── Terminal output ───────────────────────────────────────────────────────────


def _print_task_header(task, workdir: str, agent: str) -> None:
    tier = task.difficulty.tier.value
    spec_preview = task.spec[:120].replace("\n", " ")
    if len(task.spec) > 120:
        spec_preview += "..."

    print()
    print(f"  Task     : {task.id}  [{tier}]")
    print(f"  Spec     : {spec_preview}")
    print(f"  Checkout : {workdir}")
    print()
    print(f"  Open the checkout directory in {agent} and implement the task.")
    print(f"  Files written: TASK.md, .cursorrules, .cursor/rules/oe-task.mdc,")
    print(f"                 .github/copilot-instructions.md, .windsurfrules, CLAUDE.md")
    print()
    print(f"  Polling oracle every {DEFAULT_POLL_INTERVAL_S:.0f}s  (Ctrl+C to skip task)")
    print()
