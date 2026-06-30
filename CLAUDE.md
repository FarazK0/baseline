# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
bash setup_fixtures.sh                       # one-time: init git repos inside each fixture dir
python3 demo.py                              # sanity-check scoring with fake profiles (no tools needed)
python3 run_eval.py                          # run a real evaluation (needs Aider + Ollama)
python3 run_eval.py --worker my.yaml        # evaluate a custom worker config
python3 -m webapp.app                        # start the dashboard at http://localhost:5050
python3 seed_profiles.py                     # populate profiles/ with fake data for dashboard dev
```

No test suite or linter is wired yet.

## Architecture

OpenEnvelope is a self-run comparison platform for AI inference. It measures workers (hardware × model × agent triples) over task packs, then outputs the cheapest routing policy that clears a stated quality bar.

### Three units (not a "harness")

- **Worker** — a `(hardware, model, agent)` triple. Same model behind two agents = two workers.
- **Adapter** (`base.py` → `adapters/`) — one subclass per agent. Executes a task, fills `RunRecord` with telemetry. Does NOT judge pass/fail.
- **Evaluator** (`metrics.py`, `scoring.py` → `evaluator/`) — applies the task oracle, scores runs, computes Pareto frontiers.

### Transparency boundary

Workers are either glass-box (local, instrumentable) or black-box (proprietary API). This is a hard design constraint:

- Glass-box adapters MUST measure and fill `energy_joules`, `peak_ram_mb`, `peak_vram_mb`.
- Black-box adapters MUST leave those fields `None` — never guess or estimate across the boundary.
- Energy is NEVER used as a ranking axis across workers because it cannot be measured for black-box workers. It is a reported column only.

### Scoring invariant

Quality gates; cost and latency rank. A worker enters the per-tier Pareto frontier only if its `pass_rate` clears `DEFAULT_THRESHOLDS[tier]` (`scoring.py:27`). Cheap-by-failure is filtered before ranking. The headline output is `routing_policy()` — a cascade of cheapest-passing workers, one per tier.

### Directory layout

```
adapters/
  base.py               WorkerAdapter ABC, WorkerSpec, RunRecord
  glass_box.py          GlassBoxAdapter base + ShellAdapter
  assisted.py           AssistedAdapter (IDE tools: Cursor, Copilot, Windsurf, Claude Code)
  example_adapters.py   AiderAdapter (glass-box reference implementation)
  energy.py             EnergyMonitor (NVML + RAPL, gracefully absent)
evaluator/
  metrics.py            TierScore, WorkerProfile dataclasses
  scoring.py            passing_workers, pareto_frontier, routing_policy
  runner.py             evaluate() loop + run_oracle()
  profile_store.py      save/load WorkerProfile JSON
taskpacks/
  schema.py             Task, TaskPack, Oracle, Difficulty, Tier
  loader.py             load_pack() — reads pack.yaml + task YAMLs
  coding/               the v1 coding task pack (3 tasks)
fixtures/
  flask-mini/           boilerplate fixture: bare Flask app, no /health route
  flask-post-validation/ standard fixture: POST /items without input validation
  flask-auth-middleware/ complex fixture: Flask app without API key auth
profiles/               saved WorkerProfile JSON files (one per evaluation run)
webapp/
  app.py                Flask dashboard
  templates/            index.html (routing policy + worker grid), worker.html (detail)
  static/style.css      dark GitHub-inspired theme
run_eval.py             CLI entry point for evaluations
worker.example.yaml     template worker config
demo.py                 fake-profile sanity check (no external tools needed)
seed_profiles.py        populate profiles/ with fake data for dashboard development
```

### Task pack format

Tasks are YAML files (`flask-health-route-001.yaml` is the one example). Each task has a `difficulty` block (structural proxies: diff lines, files touched, test count, tool-use flag) and an `oracle` that runs a command in the worker's repo checkout — exit code 0 means pass. No judge model; no circularity.

### v2 north star

Difficulty is currently declared (human-assigned tier + structural proxies). v2 will fit difficulty from accumulated run data using item response theory, making the axis empirically calibrated.
