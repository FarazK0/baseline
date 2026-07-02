# Baseline

Run your own comparison of AI inference setups. Plug in any combination of
hardware, model, and agent scaffold. Measure them on the same standardised
tasks. Get back the cheapest combination that still clears your quality bar,
broken down by role and difficulty.

The goal is to make the inference-serving layer contestable by producing
evidence.

---

## How it works

### Three units

- **Worker** — a `(hardware, model, agent)` triple. Same model behind two agents = two distinct workers.
- **Adapter** (`adapters/`) — one class per agent scaffold. Checks out a fixture, runs the agent,
  captures energy and memory (glass-box only), and returns a `RunRecord` with raw telemetry.
  Does **not** judge pass/fail.
- **Evaluator** (`evaluator/`) — applies the task oracle, gates on quality, computes per-role
  Pareto frontiers, and outputs a routing policy.

### What a run measures

Each task produces a `RunRecord` — wall time, token counts, cost, and (for glass-box workers)
energy and memory. The evaluator aggregates these into a **role × difficulty matrix**: how the
worker performs in each domain role at each difficulty level. This is the unit of comparison,
not a single score.

The terminal output after a run shows the per-difficulty gate result (PASS/FAIL against the
quality threshold) and aggregate latency and cost. The full role breakdown is in the saved profile
and the dashboard.

### Task classification

Every task has two orthogonal labels:

- **Role** — the domain the task exercises: `backend`, `middleware`, `frontend`, `devops`,
  `system_design`, `planning`. A task can belong to multiple roles (e.g. an auth task is tagged
  `[backend, middleware]`). A run contributes to every role it belongs to.
- **Difficulty** — `boilerplate`, `standard`, or `complex`. This is the quality gate axis: a worker
  must clear the pass-rate threshold for a difficulty level to enter the routing policy.

### Transparency boundary

Workers are either **glass-box** (local, fully instrumentable) or **black-box** (proprietary API):

- Glass-box adapters measure and fill `energy_joules`, `peak_ram_mb`, `peak_vram_mb`.
- Black-box adapters leave those fields `None` — never guessed or estimated.
- Energy is **not** used as a cross-worker ranking axis because it cannot be measured for
  black-box workers. It is a reported column only.

### Scoring

Quality gates first; cost and latency rank only workers that pass.
`DEFAULT_THRESHOLDS` in `scoring.py`: boilerplate 95%, standard 80%, complex 50%.
The headline output is `routing_policy()` — cheapest-passing worker per difficulty level.

### Context window utilisation

When `context_window_tokens` is set in the worker config, the platform computes
**peak context window %** per role × difficulty cell:
`max(tokens_in / context_window_tokens × 100)` across all runs in that cell.
This shows which task classes push a model hardest against its context limit.

---

## Setup

### Prerequisites

```bash
pip install -r requirements.txt
bash setup_fixtures.sh        # one-time: initialises git repos inside each fixture directory
```

### Agent scaffolds

Baseline is agent-agnostic. Any tool that can receive a task spec and edit code in a directory
can be wrapped as a worker. Two broad categories:

**Glass-box** — model and agent scaffold run entirely on your own hardware. Energy, memory,
and latency are all measurable. Any local model server paired with any coding agent works.

**Black-box** — any CLI-based AI agent that calls out to a proprietary API. Cost and latency
are reported; energy cannot be measured. Claude Code, Copilot CLI, Gemini CLI, and similar
tools all fall into this category. For whichever one you use, provide its invocation command
in the `invoke` field of your worker config.

---

## Running an evaluation

Create a worker config (copy `worker.example.yaml` and fill it in), then:

```bash
python3 run_eval.py --worker my-worker.yaml
```

### Worker config fields

| Field | Required | Description |
|---|---|---|
| `name` | yes | Unique identifier — appears in profiles and the dashboard |
| `model` | yes | Model ID (e.g. `ollama/qwen2.5-coder:1.5b`, `claude-sonnet-4-6`) |
| `agent` | yes | Agent scaffold name (e.g. `Aider`, `Claude Code`) |
| `transparency` | yes | `glass` (local, instrumentable) or `black` (API / proprietary) |
| `hardware` | yes | Free-text hardware description |
| `offline_capable` | yes | Whether the worker needs internet access |
| `context_window_tokens` | no | Model context window size — enables peak ctx% reporting |
| `mode` | yes | `automated` (shell command) or `assisted` (manual IDE flow) |
| `invoke` | automated only | Shell command; receives task via `OE_SPEC`, `OE_WORKDIR`, `OE_MODEL` env vars |

---

## Example: Aider + Ollama (local, glass-box)

Aider is one example of a local agent scaffold. Paired with Ollama it gives a fully offline,
glass-box worker — no API cost, energy and memory are measurable.

```bash
pip install aider-chat
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5-coder:1.5b
```

```yaml
name: cpu-qwen2.5-coder-1.5b-aider
model: ollama/qwen2.5-coder:1.5b
agent: Aider
transparency: glass
hardware: "Intel i7-12700, 32GB RAM, no GPU"
offline_capable: true
supports_tool_use: false
context_window_tokens: 32768
mode: automated
```

No `invoke` field needed — AiderAdapter is the built-in handler for Aider workers.

```bash
python3 run_eval.py --worker qwen-1.5b-aider.yaml
```

---

## Example: Claude Code (black-box CLI agent)

Claude Code is one example of a black-box CLI agent. Any agent that accepts a task via an
environment variable or argument and edits files in a working directory can be wired up the
same way — substitute the `invoke` command for whichever tool you are evaluating.

```yaml
name: claudecode-haiku-4-5
model: claude-haiku-4-5
agent: Claude Code
transparency: black
hardware: "Intel i7-12700, 32GB RAM, no GPU"
offline_capable: false
supports_tool_use: true
context_window_tokens: 200000
mode: automated
invoke: claude --dangerously-skip-permissions --model claude-haiku-4-5-20251001 --print "$OE_SPEC" --output-format json
```

`--dangerously-skip-permissions` is required for unattended runs — tasks execute in
isolated throwaway directories under `/tmp` with no access to your real files.

```bash
python3 run_eval.py --worker claudecode-haiku.yaml
```

---

## Adding fixtures and tasks

1. Create a directory under `fixtures/` with source files and a `tests/` subdirectory.
2. Run `bash setup_fixtures.sh` — initialises a git repo in the new fixture directory.
3. Write a task YAML in your pack dir (copy one from `taskpacks/coding/` as a template):
   - `roles:` — one or more of `backend`, `middleware`, `frontend`, `devops`, `system_design`, `planning`
   - `difficulty.tier` — `boilerplate`, `standard`, or `complex`
   - `setup.repo` — path to the fixture directory
   - `oracle.command` — any command where exit 0 means pass
4. Run `python3 run_eval.py --pack path/to/my-pack`.

The oracle can be `pytest -q`, `cargo test`, `npm test`, or any custom script.
Fixtures can be in any language.

---

## Task packs

The v1 coding pack (`taskpacks/coding/`) has 7 tasks:

| Task | Difficulty | Roles | What the agent must do |
|---|---|---|---|
| `flask-health-route-001` | boilerplate | backend | Add a `GET /health` route |
| `flask-cors-001` | boilerplate | backend, middleware | Add CORS headers to all responses |
| `flask-pagination-001` | standard | backend | Add `limit`/`offset` pagination to `GET /items` |
| `flask-post-validation-001` | standard | backend | Validate `POST /items` input; reject bad requests with 400 |
| `python-lru-cache-001` | standard | backend | Implement an LRU cache class |
| `flask-auth-middleware-001` | complex | backend, middleware | Add API-key auth via `X-API-Key`; exempt `GET /health` |
| `python-retry-decorator-001` | complex | backend | Implement a configurable retry decorator |

---

## Dashboard

```bash
python3 -m webapp.app    # → http://localhost:5050
```

_Work in progress._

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
  metrics.py            TierScore, RoleScore, WorkerProfile dataclasses
  scoring.py            passing_workers, pareto_frontier, routing_policy
  runner.py             evaluate() loop + run_oracle()
  profile_store.py      save/load WorkerProfile JSON
taskpacks/
  schema.py             Task, TaskPack, Oracle, Difficulty, Tier, Role
  loader.py             load_pack()
  coding/               v1 coding pack (7 tasks)
fixtures/               base-state repos for each task
profiles/               saved evaluation results (one JSON per run)
webapp/                 dashboard (work in progress)
run_eval.py             CLI entry point
worker.example.yaml     worker config template
claudecode.yaml         Claude Code + Sonnet worker config
claudecode-haiku.yaml   Claude Code + Haiku worker config
demo.py                 fake-profile sanity check (no tools needed)
seed_profiles.py        populate profiles/ with fake data
```

---

## Core decisions

- **Quality is a gate, not a dimension.** Cost and latency rank only workers that pass.
  Cheap-by-failure is filtered before the frontier.
- **Role × difficulty, not a single axis.** Tasks are classified by domain role and difficulty
  independently. A worker is scored per cell in that matrix.
- **Energy is glass-box only.** It cannot be measured for black-box workers, so it is never
  used as a cross-worker ranking axis.
- **No judge model.** The oracle is a deterministic shell command. No circularity,
  no prompt-injection surface.
- **Verifying untrusted remote inference is out of scope.** Assume owned nodes.
