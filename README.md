# OpenEnvelope (working name)

Run your own comparison of AI inference setups. Plug in any combination of
hardware, model, and agent scaffold. Measure them on the same standardised
tasks. Get back the cheapest combination that still clears your quality bar,
per class of task.

The goal is to make the inference-serving layer contestable by producing
evidence, not arguments. See `DESIGN.md` for the full rationale.

---

## Quick start

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Initialise fixture repos (one-time, after clone)
bash setup_fixtures.sh

# 3. Install runtime tools (not Python packages)
#    Ollama:  https://ollama.com/install.sh
#    Aider:   pip install aider-chat

# 4. Pull a model
ollama pull qwen2.5-coder:0.5b

# 5. Run an evaluation
python3 run_eval.py --model ollama/qwen2.5-coder:0.5b --hardware "CPU only"

# 6. View the dashboard
python3 -m webapp.app          # opens at http://localhost:5050
```

No GPU required for a first run. `qwen2.5-coder:0.5b` is 397 MB and runs on CPU.

---

## How it works

### Three units

- **Worker** — a `(hardware, model, agent)` triple. Same model behind two
  agents = two distinct workers.
- **Adapter** (`adapters/`) — one class per agent scaffold. Checks out a
  fixture, runs the agent, captures energy and memory (glass-box only), and
  returns a `RunRecord` with raw telemetry. Does **not** judge pass/fail.
- **Evaluator** (`evaluator/`) — applies the task oracle, gates on quality,
  computes per-tier Pareto frontiers, and outputs a routing policy.

### Transparency boundary

Workers are either **glass-box** (local, fully instrumentable) or **black-box**
(proprietary API or IDE tool). This is a hard design constraint:

- Glass-box adapters measure and fill `energy_joules`, `peak_ram_mb`, `peak_vram_mb`.
- Black-box adapters leave those fields `None` — never guessed or estimated.
- Energy is **not** used as a ranking axis across workers, because it cannot be
  measured for black-box workers. It is a reported column only.

### Scoring

Quality gates first; cost and latency rank only workers that pass.
`DEFAULT_THRESHOLDS` in `scoring.py`: boilerplate 95%, standard 80%, complex 50%.
The headline output is `routing_policy()` — cheapest-passing worker per tier.

---

## Running a custom worker

Copy `worker.example.yaml`, fill in your config, then pass it to `run_eval.py`:

```bash
python3 run_eval.py --worker my-worker.yaml
```

To run against a different task pack:

```bash
python3 run_eval.py --worker my-worker.yaml --pack path/to/my-pack
```

Two modes:
- **automated** — provide an `invoke` shell command; OpenEnvelope drives the
  agent programmatically via `OE_SPEC`, `OE_WORKDIR`, `OE_MODEL` env vars.
- **assisted** — for IDE tools (Cursor, Copilot, Windsurf, Claude Code).
  OpenEnvelope writes the task spec into files each tool reads automatically
  (`.cursorrules`, `CLAUDE.md`, etc.) and polls the oracle while you work.

---

## Adding your own fixtures and tasks

1. Create a directory under `fixtures/` with your source files and a `tests/` subdirectory.
2. Run `bash setup_fixtures.sh` — it initialises a git repo in the new directory.
3. Write a task YAML in your pack dir (copy a file from `taskpacks/coding/` as a template).
   - Set `setup.repo` to your fixture path (e.g. `fixtures/my-fixture`)
   - Set `oracle.command` to whatever command judges the result (any exit-0 = pass check)
4. Run `python3 run_eval.py --pack path/to/my-pack`.

The oracle can be anything: `pytest -q`, `cargo test`, `npm test`, a custom script.
The fixture can be in any language — the platform is language-agnostic.

---

## Task packs

Tasks are YAML files in `taskpacks/coding/`. Each task specifies:
- `spec` — the natural-language instruction given to the agent
- `setup.repo` — path to a fixture repo (the agent's working directory)
- `oracle.command` — shell command to judge the result (exit 0 = pass)
- `difficulty.tier` — `boilerplate`, `standard`, or `complex`

The v1 coding pack has three tasks:

| Task | Tier | Fixture | What the agent must do |
|---|---|---|---|
| `flask-health-route-001` | boilerplate | `fixtures/flask-mini` | Add a `GET /health` route |
| `flask-post-validation-001` | standard | `fixtures/flask-post-validation` | Add input validation to `POST /items` |
| `flask-auth-middleware-001` | complex | `fixtures/flask-auth-middleware` | Add API-key auth middleware |

Each fixture is a git repo whose base state has failing tests. The oracle is
`pytest -q`. A worker passes a task when all tests exit 0.

---

## Layout

```
adapters/
  base.py               WorkerAdapter ABC, WorkerSpec, RunRecord
  glass_box.py          GlassBoxAdapter base + ShellAdapter
  assisted.py           AssistedAdapter for IDE tools
  example_adapters.py   AiderAdapter (glass-box reference)
  energy.py             EnergyMonitor (NVML + RAPL)
evaluator/
  metrics.py            TierScore, WorkerProfile dataclasses
  scoring.py            passing_workers, pareto_frontier, routing_policy
  runner.py             evaluate() loop + run_oracle()
  profile_store.py      save/load WorkerProfile JSON
taskpacks/
  schema.py             Task, TaskPack, Oracle, Difficulty, Tier
  loader.py             load_pack()
  coding/               v1 coding pack (3 tasks)
fixtures/               base-state repos for each task
profiles/               saved evaluation results (one JSON per run)
webapp/                 dashboard (Flask + plain CSS)
run_eval.py             CLI entry point
worker.example.yaml     worker config template
demo.py                 fake-profile sanity check (no tools needed)
```

---

## Core decisions

- **Quality is a gate, not a dimension.** Cost and latency rank only workers
  that pass. Cheap-by-failure is filtered before the frontier.
- **Energy is glass-box only.** It cannot be measured for black-box workers,
  so it is never used as a cross-worker ranking axis.
- **One frontier per tier.** Difficulty is stratified. Routing escalates from
  boilerplate → standard → complex only when a task demands it.
- **No judge model.** The oracle is a deterministic shell command. No
  circularity, no prompt-injection surface.
- **Verifying untrusted remote inference is out of scope.** Assume owned nodes.
