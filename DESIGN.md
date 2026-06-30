# OpenEnvelope

Working name. Rename freely. The name points at the core idea: characterize the operating envelope of any inference setup, so people can pick the cheapest one that does the job.

---

## 1. The movement

AI is becoming the backbone of knowledge work. The infrastructure that runs it is concentrating into a few providers. If inference becomes the substrate for most information work, and that substrate is owned by three or four companies, those companies set the price, the terms, and the ceiling on what everyone else can build. That is the monopoly risk, stated plainly.

The concentration has four layers: chip fabrication, training compute, model weights, and inference serving. This project does not touch the first three. It targets the fourth, and it depends on the third. Open model weights have to exist for any of this to matter. The goal is narrow and honest. Make the serving layer contestable.

Most arguments for decentralization are manifestos. This one is a measurement. The claim that you do not need a single provider is only convincing if you can show the alternative working. So the project produces evidence, not slogans. It runs the open, self-hosted combination next to the proprietary one, on the same task, and reports both on the same axes.

The evidence reveals one key fact: most work does not need the strongest model. A model that writes boilerplate should not cost the same as one that plans a refactor across ten files. The platform finds the cheapest combination that still clears the bar for a given class of work. That is the lever. When a person sees that a small local model handles 70% of their tasks at a fraction of the cost, with full privacy and no provider, the dependency breaks on its own. The numbers do the persuading.

The last piece is contribution. Every combination someone tests is a data point others can use. The platform is built so results accumulate in the open. The more people run their own combinations and publish the profiles, the sharper the shared picture of what works without the incumbents. Reducing the monopoly is a side effect of enough people measuring honestly.

There is no token, no coin, and no chain. That is deliberate. Decentralization here is an engineering property, not a financial one. It also removes the hardest problem the crypto inference projects face. When no money is attached to a result, almost nobody is motivated to fake it, so the platform can rely on reproducibility recipes and pinned versions instead of cryptographic proof of inference.

---

## 2. What it is

A self-run comparison platform for AI inference. You define the work you care about. You plug in any combination of hardware, model, and agent. You run them through the same evaluation. You get back a profile that tells you which combination is the cheapest one that still meets your quality bar, for each class of task.

It runs anywhere, on anything. It plugs into existing backends rather than competing with them. The output is a tradeoff view and a routing recommendation, not a single score.

---

## 3. Core concepts

The word "harness" is overloaded, so this project does not use it. The three units are precise.

**Worker.** A triple of hardware, model, and agent. The agent is the scaffold that wraps a model and turns it into work. Copilot, Replit Agent, Aider, Cline, and Cursor are agents. A worker is one specific combination, for example "RTX 4070, Qwen2.5-Coder-7B, Aider."

**Agent.** The scaffold layer. Same model behind two different agents is two different workers, because the scaffold changes the result.

**Evaluator.** The separate measurement rig. It does not do the work. It drives workers through task packs, applies the oracle to decide pass or fail, measures the axes, and emits the profile.

### Glass-box and black-box workers

Workers sit on a spectrum of transparency.

A **glass-box** worker is a local model behind an open agent. Fully instrumentable. Runs offline. The evaluator can measure energy, memory, and offline behaviour on top of quality, latency, and cost.

A **black-box** worker is a proprietary agent behind an API. The evaluator sees inputs, outputs, latency, and price, and sometimes token counts. It never sees joules and cannot force offline operation.

Both get plotted on the same axes. The universally comparable axes are quality, latency, and cost. Energy and memory are glass-box bonuses. That asymmetry is part of the point. The open combination can prove an efficiency dimension the proprietary one structurally cannot show. Each agent gets its own adapter behind a common interface. That adapter layer is the combination-agnostic abstraction and the real engineering core.

---

## 4. Metrics and scoring

### Axes

- **Quality.** Pass rate against the task oracle. For coding, unit tests pass or they do not.
- **Latency.** Time to first token, tokens per second, and p50 / p95 / p99 wallclock per task.
- **Cost.** Dollars per task. For proprietary workers this is API price. For self-hosted this is an amortized estimate from energy and hardware.
- **Energy.** Joules or watt-hours per task. Glass-box only.
- **Memory.** Peak RAM and VRAM, and quality decay as context grows. Glass-box only.
- **Autonomy.** Derived from transparency, offline capability, and data egress. Ordinal: self-hosted-offline > self-hosted-online > proprietary-api.

### Two guardrails

**Success gates, efficiency ranks.** A cheap worker that fails is not efficient, it is failing. Ranking on tokens or energy alone rewards the model that gives up early or answers tersely. So a worker must clear the quality threshold for its tier before it enters the efficiency ranking. Quality is a gate. Cost and latency rank only the survivors.

**Energy is a glass-box axis.** Never compare measured energy across the transparency boundary, because you cannot measure it for proprietary workers. Compare cost and latency universally. Report energy as an extra column the self-hosted combinations can fill.

---

## 5. Difficulty and stratification

Right-sizing only works if the platform has a defensible notion of task difficulty. Do it in two layers.

### v1: structural proxies, no model in the loop

Difficulty is computed from the task itself, not from any model's opinion of it. For a coding task:

- size of the reference diff (lines changed)
- number of files touched
- number of test cases
- whether the solution needs multi-step tool use
- complexity of the reference solution (for example cyclomatic complexity)

On top of the proxies, a coarse human tier: `boilerplate`, `standard`, `complex`.

Do not collapse this into one fake difficulty coefficient. Stratify. Compute one frontier per tier. In the boilerplate tier the cheapest passing worker is probably a small local model. In the complex tier maybe only the strong workers clear the bar at all. The right-sizing recommendation falls straight out of the stratification.

### v2: difficulty emerges from the commons

Stop declaring difficulty and let it be fitted from data. This is item response theory, the same math used to score test questions. A task most workers fail is empirically hard. A task most pass is easy. Difficulty becomes a parameter estimated from the population of results. The more people contribute runs, the better-calibrated the difficulty axis gets. Contribution is not charity. It sharpens everyone's estimates. This needs data to exist first, so it is not the first thing built, but it is the north star.

---

## 6. Output: tradeoff view and routing policy

The output that changes a decision is a tradeoff view, not a number. One Pareto frontier per task tier, plotting quality against cost and latency, with the proprietary baseline overlaid on the open combinations. That is the screen that makes someone reconsider their provider.

The recommendation surface is functionally a routing policy. "Use the weak local worker for tier-1 work, escalate to the strong worker only when it fails" is a cascade. The evaluator's job is to tell a person where their tier boundaries sit for their own task mix. So the final artifact is not a leaderboard. It is the cheapest routing policy that meets a stated quality bar.

---

## 7. Fairness and standardization

Comparable-across-the-commons fights with run-it-yourself, because agents have different capabilities and people run different hardware. The resolution is standardization where it counts:

- fixed task packs with versioned IDs
- fixed metric definitions
- mandatory hardware and software reporting attached to every profile
- pinned evaluator version

Combinations are comparable given their reported context, rather than pretending hardware does not exist.

---

## 8. Scope

### v1

- adapter interface
- one coding task pack with a test oracle
- two workers: one glass-box (local code model behind Aider) and one black-box (a proprietary baseline)
- scoring with the pass-gate and per-tier frontier
- the tradeoff view

This extends an existing FastAPI / Docker / Kubernetes / Prometheus / Grafana serving platform rather than starting fresh. The Prometheus and Grafana spine is already the instrumentation for the glass-box side.

### v2

- the open results commons
- item-response-theory difficulty
- more task packs (general assistant, RAG, tool use)

### Out of scope, on purpose

Verifying that an untrusted remote node actually ran the model honestly. That is the zkML, TEE, and redundant-execution frontier. For v1, assume trusted or self-owned nodes and mark verification out of scope. Trying to solve it will sink the project.

---

## 9. Build order

1. Adapter interface and one glass-box adapter (Aider plus a local model).
2. Task-pack format and three to five real coding tasks with test oracles, spread across tiers.
3. Evaluator loop: run worker over pack, apply oracle, collect telemetry.
4. Scoring: pass-gate, per-tier frontier.
5. One black-box adapter for the proprietary baseline.
6. Tradeoff view.
7. Profile export format, ready for a future commons.

---

## 10. Open questions

- Cost model for self-hosted workers. Amortize hardware over what lifetime, at what utilization.
- How to measure energy portably across NVIDIA, AMD, Apple Silicon, and CPU-only.
- Context-growth quality decay. Define the probe.
- Minimum reporting needed for a profile to be commons-eligible.
