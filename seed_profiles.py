"""Seed the profiles/ directory with fake but realistic profiles.

Run this to populate the dashboard before real evaluations are complete.
The profiles mirror the demo.py data: a local glass-box worker that wins
boilerplate and standard, a proprietary black-box that wins complex.

  python seed_profiles.py
"""

from evaluator.metrics import RoleScore, TierScore, WorkerProfile
from evaluator.profile_store import save_profile
from taskpacks.schema import Tier


def main():
    glass = WorkerProfile(
        worker="cpu-qwen2.5-coder-0.5b-aider",
        model="Qwen2.5-Coder-0.5B",
        agent="Aider",
        transparency="glass",
        hardware="Intel i7-12700, 32GB RAM, no GPU",
        offline_capable=True,
        pack_name="coding",
        pack_version="0.1.0",
        evaluator_version="0.1.0",
        tiers={
            "boilerplate": TierScore(Tier.BOILERPLATE, 2, 1.00, None,  6.2, 0.0, None),
            "standard":    TierScore(Tier.STANDARD,    3, 1.00, None, 14.8, 0.0, None),
            "complex":     TierScore(Tier.COMPLEX,     2, 0.00, None, 28.3, 0.0, None),
        },
        scores={
            "backend": {
                "boilerplate": RoleScore("backend", Tier.BOILERPLATE, 2, 1.00, None,  6.2, 0.0, None, 12.4),
                "standard":    RoleScore("backend", Tier.STANDARD,    3, 1.00, None, 14.8, 0.0, None, 31.7),
                "complex":     RoleScore("backend", Tier.COMPLEX,     2, 0.00, None, 28.3, 0.0, None, 78.5),
            },
            "middleware": {
                "boilerplate": RoleScore("middleware", Tier.BOILERPLATE, 1, 1.00, None,  5.8, 0.0, None, 10.1),
                "complex":     RoleScore("middleware", Tier.COMPLEX,     1, 0.00, None, 30.1, 0.0, None, 82.3),
            },
        },
    )

    black = WorkerProfile(
        worker="proprietary-baseline",
        model="undisclosed",
        agent="ProprietaryAgent",
        transparency="black",
        hardware="vendor cloud",
        offline_capable=False,
        pack_name="coding",
        pack_version="0.1.0",
        evaluator_version="0.1.0",
        tiers={
            "boilerplate": TierScore(Tier.BOILERPLATE, 2, 0.99, 0.03, 2.5),
            "standard":    TierScore(Tier.STANDARD,    3, 0.94, 0.05, 5.0),
            "complex":     TierScore(Tier.COMPLEX,     2, 0.71, 0.09, 11.0),
        },
        scores={
            "backend": {
                "boilerplate": RoleScore("backend", Tier.BOILERPLATE, 2, 0.99, 0.03, 2.5),
                "standard":    RoleScore("backend", Tier.STANDARD,    3, 0.94, 0.05, 5.0),
                "complex":     RoleScore("backend", Tier.COMPLEX,     2, 0.71, 0.09, 11.0),
            },
            "middleware": {
                "boilerplate": RoleScore("middleware", Tier.BOILERPLATE, 1, 1.00, 0.03, 2.2),
                "complex":     RoleScore("middleware", Tier.COMPLEX,     1, 0.80, 0.08, 9.5),
            },
        },
    )

    for profile in [glass, black]:
        path = save_profile(profile)
        print(f"Saved  {path}")

    print("\nDone. Run  python -m webapp.app  to view the dashboard.")


if __name__ == "__main__":
    main()
