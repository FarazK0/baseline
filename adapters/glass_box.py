"""GlassBoxAdapter — shared base for all local, instrumentable workers.

Handles the three steps that are identical for every glass-box agent:
  1. Checkout  — copy a local fixture or clone a remote repo into a fresh
                 temp directory so runs are fully isolated.
  2. Measure   — wrap the agent invocation in energy + memory monitoring.
  3. Diff      — capture the work product as a git diff after the agent runs.

Subclasses implement one method: _invoke(spec, workdir) -> dict
The dict may return any subset of: tokens_in, tokens_out, cost_usd, artifacts.

Also provides ShellAdapter — a concrete subclass for any agent invocable as
a shell command, requiring zero subclassing.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from abc import abstractmethod
from pathlib import Path
from typing import Optional

from adapters.base import RunRecord, WorkerAdapter, WorkerSpec
from adapters.energy import EnergyMonitor


class GlassBoxAdapter(WorkerAdapter):
    """Base for all glass-box adapters. Never instantiate directly."""

    def run(self, task) -> RunRecord:
        workdir = _checkout(task)
        monitor = EnergyMonitor()
        monitor.start()
        start = time.perf_counter()
        error: Optional[str] = None
        extras: dict = {}

        try:
            extras = self._invoke(task.spec, workdir) or {}
        except Exception as exc:
            error = str(exc)
        finally:
            wall = time.perf_counter() - start
            monitor.stop()

        energy_j, peak_ram_mb, peak_vram_mb = monitor.result()
        diff = _capture_diff(workdir) if not error else ""

        return RunRecord(
            task_id=task.id,
            worker=self.spec.name,
            output=diff,
            artifacts={"repo_path": workdir, **extras.get("artifacts", {})},
            wallclock_s=wall,
            tokens_in=extras.get("tokens_in"),
            tokens_out=extras.get("tokens_out"),
            cost_usd=extras.get("cost_usd"),
            energy_joules=energy_j,
            peak_ram_mb=peak_ram_mb,
            peak_vram_mb=peak_vram_mb,
            error=error,
        )

    @abstractmethod
    def _invoke(self, spec: str, workdir: str) -> dict:
        """Run the agent against the task spec in the working directory.

        Return a dict with any subset of:
            tokens_in   int
            tokens_out  int
            cost_usd    float
            artifacts   dict   — extra entries merged into RunRecord.artifacts

        Raise on unrecoverable failure. The base class catches it, records
        the error string, and still returns a RunRecord so cleanup works.
        """


class ShellAdapter(GlassBoxAdapter):
    """Glass-box adapter for any agent invocable as a shell command.

    The task spec, working directory, and model are passed via environment
    variables — no shell-escaping of arbitrary text needed:

        OE_SPEC     the full task instruction
        OE_WORKDIR  absolute path to the isolated repo checkout
        OE_MODEL    WorkerSpec.model string

    Examples:
        ShellAdapter(spec, 'my-agent --dir "$OE_WORKDIR" <<< "$OE_SPEC"')
        ShellAdapter(spec, 'python /path/to/my_agent.py')
        ShellAdapter(spec, 'cursor-agent --task-env OE_SPEC --workdir "$OE_WORKDIR"')
    """

    def __init__(self, spec: WorkerSpec, command: str):
        super().__init__(spec)
        self._command = command

    def _invoke(self, spec: str, workdir: str) -> dict:
        env = {
            **os.environ,
            "OE_SPEC": spec,
            "OE_WORKDIR": workdir,
            "OE_MODEL": self.spec.model,
        }
        proc = subprocess.run(
            self._command, shell=True, cwd=workdir, env=env,
            check=False, capture_output=True, text=True,
            timeout=300,
        )
        return _parse_shell_output(proc.stdout)


def _parse_shell_output(stdout: str) -> dict:
    """Try to extract token/cost telemetry from agent stdout.

    Handles Claude Code's --output-format json structure where the top-level
    object has a 'usage' key. All input token types (fresh + cached) are summed
    because they all occupy context window space.
    """
    import json as _json
    try:
        data = _json.loads(stdout.strip())
    except Exception:
        return {}
    usage = data.get("usage", {})
    if not usage:
        return {}
    tokens_in = (
        (usage.get("input_tokens") or 0)
        + (usage.get("cache_read_input_tokens") or 0)
        + (usage.get("cache_creation_input_tokens") or 0)
    ) or None
    tokens_out = usage.get("output_tokens") or None
    cost = data.get("total_cost_usd") or None
    return {"tokens_in": tokens_in, "tokens_out": tokens_out, "cost_usd": cost}


# ── Shared utilities ─────────────────────────────────────────────────────────


def _checkout(task) -> str:
    """Produce a fresh, isolated working directory for one task run.

    Local path → shutil.copytree  (no network, fast)
    Remote URL → git clone + checkout  (real-repo evaluation)
    """
    repo = task.setup.get("repo", "")
    base_commit = task.setup.get("base_commit", "HEAD")

    if repo.startswith(("http://", "https://", "git@")):
        return _git_clone(repo, base_commit)

    fixture = (
        Path(repo)
        if Path(repo).is_absolute()
        else Path(__file__).parent.parent / repo
    )
    dest = tempfile.mkdtemp(prefix="oe_run_")
    shutil.copytree(str(fixture), dest, dirs_exist_ok=True)
    return dest


def _git_clone(repo_url: str, base_commit: str) -> str:
    dest = tempfile.mkdtemp(prefix="oe_run_")
    if base_commit == "HEAD":
        subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, dest], check=True
        )
    else:
        subprocess.run(["git", "clone", repo_url, dest], check=True)
        subprocess.run(["git", "checkout", base_commit], cwd=dest, check=True)
    return dest


def _capture_diff(workdir: str) -> str:
    return subprocess.run(
        ["git", "diff", "HEAD"],
        cwd=workdir,
        capture_output=True,
        text=True,
    ).stdout
