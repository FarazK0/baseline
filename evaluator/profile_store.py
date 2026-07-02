"""Profile persistence.

Saves WorkerProfile objects as JSON files in the profiles/ directory.
One file per evaluation run, named: {worker}_{pack}_{timestamp}.json

The JSON format is stable — profiles are the unit of exchange, so
the schema should not change without bumping evaluator_version.
"""

from __future__ import annotations

import json
from datetime import datetime
from enum import Enum
from pathlib import Path

from evaluator.metrics import RoleScore, TierScore, WorkerProfile
from taskpacks.schema import Tier

PROFILES_DIR = Path("profiles")


def save_profile(profile: WorkerProfile) -> Path:
    PROFILES_DIR.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = profile.worker.replace("/", "-").replace(" ", "_")
    path = PROFILES_DIR / f"{slug}_{profile.pack_name}_{ts}.json"
    path.write_text(json.dumps(_serialize(profile), indent=2))
    return path


def load_all_profiles() -> list[WorkerProfile]:
    if not PROFILES_DIR.exists():
        return []
    profiles = []
    for path in sorted(PROFILES_DIR.glob("*.json")):
        try:
            profiles.append(_deserialize(json.loads(path.read_text())))
        except Exception:
            pass
    return profiles


def _serialize(profile: WorkerProfile) -> dict:
    import dataclasses
    return json.loads(
        json.dumps(dataclasses.asdict(profile), default=_encode)
    )


def _encode(obj):
    if isinstance(obj, Enum):
        return obj.value
    raise TypeError(f"not serializable: {type(obj)}")


def _deserialize(data: dict) -> WorkerProfile:
    tiers = {}
    for tier_name, ts in data.get("tiers", {}).items():
        tiers[tier_name] = TierScore(
            tier=Tier(ts["tier"]),
            n_tasks=ts["n_tasks"],
            pass_rate=ts["pass_rate"],
            median_cost_usd=ts.get("median_cost_usd"),
            median_latency_s=ts.get("median_latency_s"),
            median_energy_j=ts.get("median_energy_j"),
            peak_vram_mb=ts.get("peak_vram_mb"),
            peak_ctx_pct=ts.get("peak_ctx_pct"),
        )

    scores: dict[str, dict[str, RoleScore]] = {}
    for role_name, role_tiers in data.get("scores", {}).items():
        scores[role_name] = {}
        for tier_name, rs in role_tiers.items():
            scores[role_name][tier_name] = RoleScore(
                role=rs.get("role", role_name),
                tier=Tier(rs["tier"]),
                n_tasks=rs["n_tasks"],
                pass_rate=rs["pass_rate"],
                median_cost_usd=rs.get("median_cost_usd"),
                median_latency_s=rs.get("median_latency_s"),
                median_energy_j=rs.get("median_energy_j"),
                peak_vram_mb=rs.get("peak_vram_mb"),
                peak_ctx_pct=rs.get("peak_ctx_pct"),
            )

    return WorkerProfile(
        worker=data["worker"],
        model=data["model"],
        agent=data["agent"],
        transparency=data["transparency"],
        hardware=data["hardware"],
        offline_capable=data["offline_capable"],
        pack_name=data["pack_name"],
        pack_version=data["pack_version"],
        evaluator_version=data["evaluator_version"],
        tiers=tiers,
        scores=scores,
    )
