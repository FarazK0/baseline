"""Evaluator loop.

Drives a WorkerAdapter over a TaskPack, applies the oracle to each RunRecord,
aggregates results into TierScores, and returns a WorkerProfile.

The three responsibilities are kept separate:
  run_oracle  — subprocess execution only; sets record.success and record.error
  evaluate    — the main loop; calls the adapter, calls the oracle, cleans up
  _build_profile / _score_tier — pure aggregation; no I/O
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
from collections import defaultdict
from statistics import median
from typing import Optional

from adapters.base import RunRecord, Transparency, WorkerAdapter, WorkerSpec
from evaluator.metrics import TierScore, WorkerProfile
from taskpacks.schema import Task, TaskPack, Tier

EVALUATOR_VERSION = "0.1.0"


def run_oracle(record: RunRecord, task: Task) -> bool:
    """Run the oracle command in the repo checkout. Sets record.error on failure.

    Returns True if the command exits 0, False for any other outcome
    (non-zero exit, timeout, missing repo path).
    """
    repo_path = record.artifacts.get("repo_path")
    if not repo_path:
        record.error = "no repo_path in artifacts"
        return False

    oracle = task.oracle
    try:
        result = subprocess.run(
            shlex.split(oracle.command),
            cwd=repo_path,
            capture_output=True,
            timeout=oracle.timeout_s,
        )
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        record.error = f"oracle timed out after {oracle.timeout_s}s"
        return False
    except Exception as e:
        record.error = str(e)
        return False


def evaluate(
    adapter: WorkerAdapter,
    pack: TaskPack,
    *,
    cleanup: bool = True,
    on_task_done=None,
) -> WorkerProfile:
    """Run every task in the pack through the adapter, score, and return a profile.

    If the adapter raises on a task, the run is recorded as a failure with
    error set rather than crashing the whole evaluation.

    cleanup=True (default) removes each repo checkout after the oracle runs.
    Set to False to keep checkouts on disk for debugging.

    on_task_done(task, record) is called after each task completes, for
    progress reporting.
    """
    pairs: list[tuple[Task, RunRecord]] = []

    for task in pack.tasks:
        try:
            record = adapter.run(task)
        except Exception as exc:
            record = RunRecord(
                task_id=task.id,
                worker=adapter.spec.name,
                output="",
                error=str(exc),
            )

        record.success = run_oracle(record, task)

        if cleanup:
            _cleanup(record)

        pairs.append((task, record))

        if on_task_done:
            on_task_done(task, record)

    return _build_profile(adapter.spec, pack, pairs)


def _build_profile(
    spec: WorkerSpec,
    pack: TaskPack,
    pairs: list[tuple[Task, RunRecord]],
) -> WorkerProfile:
    by_tier: dict[Tier, list[RunRecord]] = defaultdict(list)
    for task, record in pairs:
        by_tier[task.difficulty.tier].append(record)

    tiers = {
        tier.value: _score_tier(tier, records, spec.transparency)
        for tier, records in by_tier.items()
    }

    return WorkerProfile(
        worker=spec.name,
        model=spec.model,
        agent=spec.agent,
        transparency=spec.transparency.value,
        hardware=spec.hardware,
        offline_capable=spec.offline_capable,
        pack_name=pack.name,
        pack_version=pack.version,
        evaluator_version=EVALUATOR_VERSION,
        tiers=tiers,
    )


def _score_tier(
    tier: Tier,
    records: list[RunRecord],
    transparency: Transparency,
) -> TierScore:
    n = len(records)
    pass_rate = sum(1 for r in records if r.success) / n if n else 0.0

    costs = [r.cost_usd for r in records if r.cost_usd is not None]
    median_cost: Optional[float] = median(costs) if costs else None
    median_latency: Optional[float] = median(r.wallclock_s for r in records) if records else None

    median_energy: Optional[float] = None
    peak_vram: Optional[float] = None
    if transparency == Transparency.GLASS:
        energies = [r.energy_joules for r in records if r.energy_joules is not None]
        median_energy = median(energies) if energies else None
        vrams = [r.peak_vram_mb for r in records if r.peak_vram_mb is not None]
        peak_vram = max(vrams) if vrams else None

    return TierScore(
        tier=tier,
        n_tasks=n,
        pass_rate=pass_rate,
        median_cost_usd=median_cost,
        median_latency_s=median_latency,
        median_energy_j=median_energy,
        peak_vram_mb=peak_vram,
    )


def _cleanup(record: RunRecord) -> None:
    repo_path = record.artifacts.get("repo_path")
    if repo_path:
        shutil.rmtree(repo_path, ignore_errors=True)
