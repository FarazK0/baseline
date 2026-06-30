"""Run an evaluation and save the profile.

Usage:
  # With a worker config file (recommended):
  python run_eval.py --worker my-worker.yaml

  # Quick run with CLI flags (automated/Aider only):
  python run_eval.py --model ollama/qwen2.5-coder:0.5b --hardware "Intel i7, 32GB"

  # Use your own task pack:
  python run_eval.py --worker my-worker.yaml --pack path/to/my-pack

  # Keep checkouts on disk for debugging:
  python run_eval.py --worker my-worker.yaml --no-cleanup

Adding your own tasks:
  1. Create a fixture: add a directory under fixtures/ with source files + tests.
  2. Run: bash setup_fixtures.sh   (initialises git in the new fixture dir)
  3. Write a task YAML in your pack dir (see taskpacks/coding/ for examples).
  4. Point --pack at your pack dir and run.

See worker.example.yaml for the worker config format.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import yaml

from adapters.assisted import AssistedAdapter
from adapters.base import Transparency, WorkerSpec
from adapters.example_adapters import AiderAdapter
from adapters.glass_box import ShellAdapter
from evaluator.profile_store import save_profile
from evaluator.runner import evaluate
from taskpacks.loader import load_pack
from taskpacks.schema import Tier

DEFAULT_THRESHOLDS = {Tier.BOILERPLATE: 0.95, Tier.STANDARD: 0.80, Tier.COMPLEX: 0.50}


def _load_worker(path: str) -> tuple[WorkerSpec, str, str]:
    """Parse a worker YAML. Returns (spec, mode, invoke_command)."""
    data = yaml.safe_load(Path(path).read_text())
    spec = WorkerSpec(
        name=data["name"],
        model=data.get("model", "unknown"),
        agent=data.get("agent", "unknown"),
        transparency=Transparency(data.get("transparency", "black")),
        hardware=data.get("hardware", "unknown"),
        offline_capable=data.get("offline_capable", False),
        supports_tool_use=data.get("supports_tool_use", True),
        notes=data.get("notes", ""),
    )
    return spec, data.get("mode", "automated"), data.get("invoke", "")


def _make_adapter(spec, mode, invoke):
    if mode == "assisted":
        return AssistedAdapter(spec)
    if invoke:
        return ShellAdapter(spec, invoke)
    return AiderAdapter(spec)


def _progress(task, record):
    status = "PASS" if record.success else "FAIL"
    wall = f"{record.wallclock_s:.1f}s"
    err = f"  ({record.error})" if record.error else ""
    tier = task.difficulty.tier.value
    print(f"  {status}  {task.id}  [{tier}]  {wall}{err}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", metavar="FILE",
                        help="Worker config YAML (see worker.example.yaml)")
    parser.add_argument("--model", default="ollama/qwen2.5-coder:0.5b",
                        help="Model string — used when --worker is not given")
    parser.add_argument("--hardware", default="CPU",
                        help="Hardware description — used when --worker is not given")
    parser.add_argument("--name", default=None)
    parser.add_argument("--pack", default="taskpacks/coding",
                        help="Path to a task pack directory (default: taskpacks/coding)")
    parser.add_argument("--no-cleanup", action="store_true",
                        help="Keep repo checkouts on disk after the oracle runs")
    args = parser.parse_args()

    if args.worker:
        spec, mode, invoke = _load_worker(args.worker)
    else:
        slug = args.model.replace("/", "-").replace(":", "-")
        spec = WorkerSpec(
            name=args.name or f"{slug}-aider",
            model=args.model,
            agent="Aider",
            transparency=Transparency.GLASS,
            hardware=args.hardware,
            offline_capable=True,
            supports_tool_use=True,
        )
        mode, invoke = "automated", ""

    adapter = _make_adapter(spec, mode, invoke)
    pack = load_pack(args.pack)

    print(f"\nWorker   : {spec.name}")
    print(f"Model    : {spec.model}")
    print(f"Agent    : {spec.agent}  [{mode}]")
    print(f"Hardware : {spec.hardware}")
    print(f"Pack     : {pack.name} v{pack.version}  ({len(pack.tasks)} tasks)")

    # Assisted mode prints its own per-task header; automated mode uses _progress.
    progress_cb = None if mode == "assisted" else _progress
    if mode != "assisted":
        print()

    profile = evaluate(
        adapter, pack,
        cleanup=not args.no_cleanup,
        on_task_done=progress_cb,
    )

    print()
    print("Results:")
    for tier in Tier:
        ts = profile.tiers.get(tier.value)
        if ts is None:
            continue
        bar = DEFAULT_THRESHOLDS[tier]
        gate = "PASS" if ts.pass_rate >= bar else "FAIL"
        lat = f"  {ts.median_latency_s:.1f}s" if ts.median_latency_s else ""
        cost = f"  ${ts.median_cost_usd:.4f}/task" if ts.median_cost_usd else ""
        print(f"  [{gate}]  {tier.value:12}  pass={ts.pass_rate:.0%}{lat}{cost}")

    path = save_profile(profile)
    print(f"\nProfile saved → {path}")
    print("Run  python -m webapp.app  to view the dashboard.\n")


if __name__ == "__main__":
    main()
