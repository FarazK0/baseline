"""Runnable demo. No real backends. Builds two fake worker profiles, one
glass-box and one black-box, and prints the per-tier routing policy so you can
see the output shape before wiring real adapters.

Run: python demo.py
"""

from taskpacks.schema import Tier
from evaluator.metrics import TierScore, WorkerProfile
from evaluator.scoring import passing_workers, pareto_frontier, routing_policy


def fake_profiles():
    local = WorkerProfile(
        worker="rtx4070-qwen2.5-coder-7b-aider",
        model="Qwen2.5-Coder-7B", agent="Aider", transparency="glass",
        hardware="RTX 4070 12GB", offline_capable=True,
        pack_name="coding", pack_version="0.1.0", evaluator_version="0.1.0",
        tiers={
            "boilerplate": TierScore(Tier.BOILERPLATE, 20, 0.98, 0.001, 4.0, 900.0, 8200),
            "standard":    TierScore(Tier.STANDARD, 20, 0.82, 0.002, 9.0, 2100.0, 8200),
            "complex":     TierScore(Tier.COMPLEX, 20, 0.30, 0.004, 18.0, 4400.0, 8200),
        },
    )
    proprietary = WorkerProfile(
        worker="proprietary-baseline",
        model="undisclosed", agent="ProprietaryAgent", transparency="black",
        hardware="vendor cloud", offline_capable=False,
        pack_name="coding", pack_version="0.1.0", evaluator_version="0.1.0",
        tiers={
            "boilerplate": TierScore(Tier.BOILERPLATE, 20, 0.99, 0.03, 2.5),
            "standard":    TierScore(Tier.STANDARD, 20, 0.94, 0.05, 5.0),
            "complex":     TierScore(Tier.COMPLEX, 20, 0.71, 0.09, 11.0),
        },
    )
    return [local, proprietary]


def main():
    profiles = fake_profiles()

    print("Per-tier Pareto frontier (passing workers only):\n")
    for tier in Tier:
        passing = passing_workers(profiles, tier)
        front = pareto_frontier(passing)
        names = ", ".join(f"{p.worker} (pass={p.pass_rate:.0%}, ${p.cost_usd})" for p in front)
        print(f"  {tier.value:12} -> {names or 'no worker clears the bar'}")

    print("\nRouting policy (cheapest passing worker per tier):\n")
    for tier_name, pick in routing_policy(profiles).items():
        if pick is None:
            print(f"  {tier_name:12} -> escalate / none qualifies")
        else:
            print(f"  {tier_name:12} -> {pick.worker}  (${pick.cost_usd}/task, {pick.latency_s}s)")

    print(
        "\nReading: cheap local model wins boilerplate and standard, "
        "proprietary only earns its cost on complex.\n"
    )


if __name__ == "__main__":
    main()
