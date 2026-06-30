"""Energy and memory monitoring for glass-box adapters.

Wraps two measurement sources:
- NVML (pynvml): polls GPU power draw every 100ms, integrates to joules,
  tracks peak VRAM.
- RAPL: reads Intel/AMD CPU energy counters from sysfs before and after the
  run — no polling needed, the kernel accumulates the counter.

If either source is unavailable (wrong hardware, missing driver, no pynvml),
its contribution is silently dropped. The result fields go None rather than
being estimated — that is correct, not lazy.

Usage:
    mon = EnergyMonitor()
    mon.start()
    # ... do work ...
    mon.stop()
    energy_j, peak_ram_mb, peak_vram_mb = mon.result()
"""

from __future__ import annotations

import platform
import resource
import threading
import time
from pathlib import Path
from typing import Optional


# RAPL energy counter for the CPU package (core + uncore, excludes GPU).
_RAPL_PACKAGE = Path("/sys/class/powercap/intel-rapl/intel-rapl:0/energy_uj")
# DRAM domain, present on server and some desktop Intel chips.
_RAPL_DRAM = Path("/sys/class/powercap/intel-rapl/intel-rapl:0/intel-rapl:0:1/energy_uj")


def _read_uj(path: Path) -> Optional[int]:
    try:
        return int(path.read_text())
    except Exception:
        return None


class EnergyMonitor:

    def __init__(self, poll_interval_s: float = 0.1):
        self._interval = poll_interval_s
        self._thread: Optional[threading.Thread] = None
        self._running = False

        # NVML state
        self._nvml = None
        self._gpu_handle = None
        self._gpu_samples: list[tuple[float, float]] = []  # (watts, monotonic_time)
        self._peak_vram_bytes: int = 0

        # RAPL state
        self._rapl_start: Optional[tuple[int, Optional[int]]] = None  # (pkg_uj, dram_uj)
        self._rapl_end: Optional[tuple[int, Optional[int]]] = None

        self._init_nvml()

    def _init_nvml(self) -> None:
        try:
            import pynvml
            pynvml.nvmlInit()
            self._gpu_handle = pynvml.nvmlDeviceGetHandleByIndex(0)
            self._nvml = pynvml
        except Exception:
            pass

    def _read_rapl(self) -> Optional[tuple[int, Optional[int]]]:
        pkg = _read_uj(_RAPL_PACKAGE)
        if pkg is None:
            return None
        return (pkg, _read_uj(_RAPL_DRAM))

    def _poll_loop(self) -> None:
        while self._running:
            t = time.monotonic()
            if self._nvml is not None:
                try:
                    mw = self._nvml.nvmlDeviceGetPowerUsage(self._gpu_handle)
                    info = self._nvml.nvmlDeviceGetMemoryInfo(self._gpu_handle)
                    self._gpu_samples.append((mw / 1000.0, t))
                    if info.used > self._peak_vram_bytes:
                        self._peak_vram_bytes = info.used
                except Exception:
                    pass
            time.sleep(self._interval)

    def start(self) -> None:
        self._rapl_start = self._read_rapl()
        self._running = True
        self._thread = threading.Thread(target=self._poll_loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        self._rapl_end = self._read_rapl()

    def result(self) -> tuple[Optional[float], Optional[float], Optional[float]]:
        """Returns (energy_joules, peak_ram_mb, peak_vram_mb).

        Any field is None if the relevant source was unavailable or failed.
        """
        energy_j: Optional[float] = None

        # GPU energy: trapezoid integration over power samples.
        if len(self._gpu_samples) >= 2:
            gpu_j = 0.0
            for i in range(1, len(self._gpu_samples)):
                p0, t0 = self._gpu_samples[i - 1]
                p1, t1 = self._gpu_samples[i]
                gpu_j += (p0 + p1) / 2.0 * (t1 - t0)
            energy_j = gpu_j

        # CPU energy: RAPL counter delta.
        if self._rapl_start is not None and self._rapl_end is not None:
            pkg_j = (self._rapl_end[0] - self._rapl_start[0]) / 1_000_000.0
            dram_j = 0.0
            if self._rapl_start[1] is not None and self._rapl_end[1] is not None:
                dram_j = (self._rapl_end[1] - self._rapl_start[1]) / 1_000_000.0
            energy_j = (energy_j or 0.0) + pkg_j + dram_j

        # Peak VRAM.
        peak_vram_mb = (
            self._peak_vram_bytes / (1024 * 1024)
            if self._peak_vram_bytes > 0
            else None
        )

        # Peak RAM of child processes (Aider subprocess).
        # ru_maxrss: kilobytes on Linux, bytes on macOS.
        try:
            ru = resource.getrusage(resource.RUSAGE_CHILDREN)
            divisor = 1024 if platform.system() == "Linux" else (1024 * 1024)
            peak_ram_mb = ru.ru_maxrss / divisor if ru.ru_maxrss > 0 else None
        except Exception:
            peak_ram_mb = None

        return energy_j, peak_ram_mb, peak_vram_mb
