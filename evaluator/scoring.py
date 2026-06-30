"""Scoring and the right-sizing output.

Two ideas implemented here:

1. Pass-gate then efficiency. A worker enters the frontier for a tier only if
   its pass_rate clears the quality bar for that tier. Cheap-by-failure is
   filtered out before ranking.

2. Per-tier Pareto frontier over (cost, latency), minimizing both. The
   cheapest passing worker per tier is the right-sizing recommendation, and the
   set of per-tier choices is a routing policy (a cascade).

Energy is deliberately NOT used as a ranking axis across workers, because it
cannot be measured for black-box workers. It rides along as a reported column.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from taskpacks.schema import Tier
from evaluator.metrics import TierScore, WorkerProfile

# Quality bar per tier. Tune per pack. Boilerplate should be near-solved by
# anything worth using; complex tasks earn a lower acceptable bar.
DEFAULT_THRESHOLDS: dict[Tier, float] = {
    Tier.BOILERPLATE: 0.95,
    Tier.STANDARD: 0.80,
    Tier.COMPLEX: 0.50,
}


@dataclass
class FrontierPoint:
    worker: str
    pass_rate: float
    cost_usd: Optional[float]
    latency_s: Optional[float]
    transparency: str


def _dominates(a: FrontierPoint, b: FrontierPoint) -> bool:
    """a dominates b if a is no worse on both cost and latency and strictly
    better on at least one. Missing values are treated as worst (inf)."""
    ac, al = _inf(a.cost_usd), _inf(a.latency_s)
    bc, bl = _inf(b.cost_usd), _inf(b.latency_s)
    no_worse = ac <= bc and al <= bl
    strictly_better = ac < bc or al < bl
    return no_worse and strictly_better


def _inf(x: Optional[float]) -> float:
    return float("inf") if x is None else x


def passing_workers(
    profiles: list[WorkerProfile],
    tier: Tier,
    thresholds: dict[Tier, float] = None,
) -> list[FrontierPoint]:
    """All workers that clear the quality bar for this tier. The gate."""
    thresholds = thresholds or DEFAULT_THRESHOLDS
    bar = thresholds[tier]
    out: list[FrontierPoint] = []
    for p in profiles:
        ts: TierScore = p.tiers.get(tier.value)
        if ts is None or not ts.clears(bar):
            continue
        out.append(
            FrontierPoint(
                worker=p.worker,
                pass_rate=ts.pass_rate,
                cost_usd=ts.median_cost_usd,
                latency_s=ts.median_latency_s,
                transparency=p.transparency,
            )
        )
    return out


def pareto_frontier(points: list[FrontierPoint]) -> list[FrontierPoint]:
    """Non-dominated set over (cost, latency), both minimized."""
    frontier = []
    for p in points:
        if not any(_dominates(q, p) for q in points if q is not p):
            frontier.append(p)
    return frontier


def cheapest_passing(points: list[FrontierPoint]) -> Optional[FrontierPoint]:
    """The right-sizing pick for a tier: lowest cost among passing workers,
    latency as tiebreak."""
    if not points:
        return None
    return min(points, key=lambda p: (_inf(p.cost_usd), _inf(p.latency_s)))


def routing_policy(
    profiles: list[WorkerProfile],
    thresholds: dict[Tier, float] = None,
) -> dict[str, Optional[FrontierPoint]]:
    """The headline output. For each tier, the cheapest worker that clears the
    bar. Read top to bottom it is a cascade: run the cheap tier-1 pick first,
    escalate only when a task needs a harder tier."""
    result = {}
    for tier in Tier:
        passing = passing_workers(profiles, tier, thresholds)
        result[tier.value] = cheapest_passing(passing)
    return result
