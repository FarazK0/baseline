"""Metric schema.

Defines the scored result of one worker over one task pack: the pass rate that
gates everything, the efficiency axes, and the glass-box-only axes. Also the
WorkerProfile that gets exported and, later, published to the commons.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from taskpacks.schema import Tier


@dataclass
class TierScore:
    """A worker's result within one difficulty tier. Quality gates; cost and
    latency rank only if quality clears the threshold."""
    tier: Tier
    n_tasks: int
    pass_rate: float                       # quality, the gate
    median_cost_usd: Optional[float] = None
    median_latency_s: Optional[float] = None

    # Glass-box only; None for black-box workers.
    median_energy_j: Optional[float] = None
    peak_vram_mb: Optional[float] = None

    def clears(self, threshold: float) -> bool:
        return self.pass_rate >= threshold


@dataclass
class WorkerProfile:
    """Full result for one worker across a pinned task pack. This is the unit
    that gets compared and, in v2, published. Context fields are mandatory so
    profiles stay comparable."""
    worker: str
    model: str
    agent: str
    transparency: str
    hardware: str
    offline_capable: bool

    pack_name: str
    pack_version: str                      # pinned; comparisons require a match
    evaluator_version: str

    tiers: dict[str, TierScore] = field(default_factory=dict)

    def autonomy_rank(self) -> int:
        """Ordinal autonomy axis. Higher is more independent of any provider."""
        if self.transparency == "glass" and self.offline_capable:
            return 2     # self-hosted, offline
        if self.transparency == "glass":
            return 1     # self-hosted, needs network
        return 0         # proprietary API
