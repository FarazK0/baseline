# OpenEnvelope (working name)

Run your own comparison of AI inference setups. Plug in any combination of
hardware, model, and agent scaffold. Measure them on the same standardised
tasks. Get back the cheapest combination that still clears your quality bar,
broken down by role and difficulty.

The goal is to make the inference-serving layer contestable by producing
evidence, not arguments.

---

## Quick start

### Option A — Local model via Aider + Ollama (no API key needed)

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Install Ollama  (https://ollama.com/install.sh)
#    Install Aider
pip install aider-chat

# 3. Pull a model
ollama pull qwen2.5-coder:1.5b

# 4. Initialise fixture repos (one-time, after clone)
bash setup_fixtures.sh

# 5. Run an evaluation
python3 run_eval.py --model ollama/qwen2.5-coder:1.5b --hardware "your hardware"
```

No GPU required. `qwen2.5-coder:1.5b` is ~1 GB and runs on CPU.

### Option B — Claude Code CLI (requires Anthropic API key)

```bash
# 1. Install Python dependencies
pip install -r requirements.txt

# 2. Install Claude Code
npm install -g @anthropic-ai/claude-code

# 3. Authenticate
claude login

# 4. Initialise fixture repos (one-time, after clone)
bash setup_fixtures.sh

# 5. Create a worker config (copy and edit claudecode.yaml as a template)
#    Then run:
python3 run_eval.py --worker claudecode.yaml
```

---

## Terminal output

A run prints a live task ticker followed by a results summary:

```
Worker   : claudecode-haiku-4-5
Model    : claude-haiku-4-5
Agent    : Claude Code  [automated]
Hardware : Intel i7-12700, 32GB RAM, no GPU
Pack     : coding v0.1.0  (7 tasks)

  PASS  [1/7]  coding/flask-auth-middleware-001  [complex]  17.2s
  PASS  [2/7]  coding/flask-cors-001  [boilerplate]  25.6s
  PASS  [3/7]  coding/flask-health-route-001  [boilerplate]  9.3s
  PASS  [4/7]  coding/flask-pagination-001  [standard]  16.0s
  PASS  [5/7]  coding/flask-post-validation-001  [standard]  22.5s
  PASS  [6/7]  coding/python-lru-cache-001  [standard]  20.8s
  PASS  [7/7]  coding/python-retry-decorator-001  [complex]  46.9s

Results:
  [PASS]  boilerplate   pass=100%  17.4s  $0.0299/task
  [PASS]  standard      pass=100%  20.8s  $0.0301/task
  [PASS]  complex       pass=100%  32.1s  $0.0454/task

Profile saved → profiles/claudecode-haiku-4-5_coding_20260702_120245.json
```

Each task line shows: `PASS/FAIL · [index/total] · task-id · [difficulty] · wall time`.
The results summary shows per-difficulty aggregate metrics and whether the worker
clears the quality gate for that difficulty. Cost appears only when the adapter
reports it (Claude Code does; Aider + Ollama does not, since there is no API cost).

---

## How it works

### Three units

- **Worker** — a `(hardware, model, agent)` triple. Same model behind two
  agents = two distinct workers.
- **Adapter** (`adapters/`) — one class per agent scaffold. Checks out a
  fixture, runs the agent, captures energy and memory (glass-box only), and
  returns a `RunRecord` with raw telemetry. Does **not** judge pass/fail.
- **Evaluator** (`evaluator/`) — applies the task oracle, gates on quality,
  computes per-role Pareto frontiers, and outputs a routing policy.

### Task classification

Every task has two orthogonal labels:

- **Role** — the domain the task exercises: `backend`, `middleware`, `frontend`,
  `devops`, `system_design`, `planning`. A task can belong to multiple roles
  (e.g. an auth task is tagged `[backend, middleware]`). A run is counted in
  every role it belongs to.
- **Difficulty** — `boilerplate`, `standard`, or `complex`. This is the quality
  gate axis: a worker must clear the pass-rate threshold for a difficulty level
  to qualify for the routing policy.

Results are reported as a **role × difficulty matrix** — how the worker performs
in each role at each difficulty level.

### Transparency boundary

Workers are either **glass-box** (local, fully instrumentable) or **black-box**
(proprietary API or IDE tool):

- Glass-box adapters measure and fill `energy_joules`, `peak_ram_mb`, `peak_vram_mb`.
- Black-box adapters leave those fields `None` — never guessed or estimated.
- Energy is **not** used as a ranking axis across workers because it cannot be
  measured for black-box workers. It is a reported column only.

### Scoring

Quality gates first; cost and latency rank only workers that pass.
`DEFAULT_THRESHOLDS` in `scoring.py`: boilerplate 95%, standard 80%, complex 50%.
The headline output is `routing_policy()` — cheapest-passing worker per difficulty.

### Context window utilisation

When `context_window_tokens` is set in the worker config, the platform computes
**peak context window %** per role × difficulty cell:
`max(tokens_in / context_window_tokens × 100)` across all runs in that cell.
This shows which task classes push a model hardest against its context limit.

---

## Worker config

Copy `worker.example.yaml`, fill it in, then pass it to `run_eval.py`:

```bash
python3 run_eval.py --worker my-worker.yaml
```

Key fields:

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

**Automated mode example (Aider + Ollama):**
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
_(No `invoke` needed — AiderAdapter is the default for non-Claude-Code automated runs.)_

**Automated mode example (Claude Code):**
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

The `--dangerously-skip-permissions` flag is required for unattended runs because
`claude --print` runs in isolated throwaway directories under `/tmp` and needs
write access without prompting.

---

## Adding your own fixtures and tasks

1. Create a directory under `fixtures/` with source files and a `tests/` subdirectory.
2. Run `bash setup_fixtures.sh` — it initialises a git repo in the new fixture directory.
3. Write a task YAML in your pack dir (copy one from `taskpacks/coding/` as a template).
   - Set `roles:` to one or more of: `backend`, `middleware`, `frontend`, `devops`, `system_design`, `planning`
   - Set `difficulty.tier` to `boilerplate`, `standard`, or `complex`
   - Set `setup.repo` to your fixture path
   - Set `oracle.command` to whatever judges the result (exit 0 = pass)
4. Run `python3 run_eval.py --pack path/to/my-pack`.

The oracle can be anything: `pytest -q`, `cargo test`, `npm test`, a custom script.
Fixtures can be in any language — the platform is language-agnostic.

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

Each fixture is a git repo whose base state has failing tests. The oracle is
`pytest -q`. A worker passes a task when all tests exit 0.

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

- **Quality is a gate, not a dimension.** Cost and latency rank only workers
  that pass. Cheap-by-failure is filtered before the frontier.
- **Role × difficulty, not a single axis.** Tasks are classified by domain role
  and difficulty independently. A worker is scored per cell in that matrix.
- **Energy is glass-box only.** It cannot be measured for black-box workers,
  so it is never used as a cross-worker ranking axis.
- **No judge model.** The oracle is a deterministic shell command. No
  circularity, no prompt-injection surface.
- **Verifying untrusted remote inference is out of scope.** Assume owned nodes.
