"""Worker adapter interface.

A worker is a (hardware, model, agent) triple. Every agent gets an adapter
behind this common interface. The adapter executes a task and returns a raw
run record with telemetry. It does NOT decide pass or fail. The evaluator
applies the task oracle to do that.

Glass-box adapters (local model + open agent) fill in energy and memory.
Black-box adapters (proprietary API) leave them as None.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Transparency(str, Enum):
    GLASS = "glass"   # self-hosted, instrumentable, can run offline
    BLACK = "black"   # proprietary API, opaque


@dataclass
class WorkerSpec:
    """Identity and reported context for one worker. Required for any profile
    to be comparable across the commons."""
    name: str                      # e.g. "rtx4070-qwen2.5-coder-7b-aider"
    model: str                     # e.g. "Qwen2.5-Coder-7B"
    agent: str                     # e.g. "Aider", "Replit", "Copilot"
    transparency: Transparency
    hardware: str                  # e.g. "RTX 4070 12GB, Ryzen 7 5800X, 32GB"
    offline_capable: bool
    supports_tool_use: bool
    context_window_tokens: Optional[int] = None  # used to compute peak ctx% per run
    notes: str = ""


@dataclass
class RunRecord:
    """Raw result of running one task on one worker. The evaluator turns this
    into scores. `success` is left None here and set later by the oracle."""
    task_id: str
    worker: str
    output: str                          # the work product (e.g. a diff)
    artifacts: dict = field(default_factory=dict)  # files, logs, anything the oracle needs

    # Universal telemetry (every worker fills these)
    wallclock_s: float = 0.0
    ttft_s: Optional[float] = None
    tokens_in: Optional[int] = None
    tokens_out: Optional[int] = None
    cost_usd: Optional[float] = None

    # Glass-box only (black-box leaves None)
    energy_joules: Optional[float] = None
    peak_ram_mb: Optional[float] = None
    peak_vram_mb: Optional[float] = None

    # Filled by the evaluator, not the adapter
    success: Optional[bool] = None
    error: Optional[str] = None


class WorkerAdapter(ABC):
    """Implement one subclass per agent. Keep execution and telemetry here.
    Keep judging out of here."""

    def __init__(self, spec: WorkerSpec):
        self.spec = spec

    @abstractmethod
    def run(self, task: "Task") -> RunRecord:  # noqa: F821
        """Execute the task and return a RunRecord with telemetry filled in.
        Glass-box adapters should populate energy and memory. Black-box
        adapters should leave those as None and never guess."""
        raise NotImplementedError

    def available(self) -> bool:
        """Override to check the backend is reachable (model loaded, API key
        present, etc.) before a run."""
        return True
