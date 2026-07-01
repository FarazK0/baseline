"""Reference adapter implementations.

AiderAdapter  — glass-box reference. Implements only _invoke(); the base class
                (GlassBoxAdapter) handles checkout, energy monitoring, and diff capture.
"""

from __future__ import annotations

import re
import subprocess
from typing import Optional

from adapters.glass_box import GlassBoxAdapter


class AiderAdapter(GlassBoxAdapter):
    """Glass-box: local code model driven by Aider.

    Expects the model to be reachable via Aider's backend configuration
    (Ollama, llama.cpp OpenAI-compat endpoint, etc.). Set OPENAI_API_BASE
    and OPENAI_API_KEY in the environment if needed.
    """

    # Maximum seconds to wait for Aider to finish a single task.
    INVOKE_TIMEOUT_S = 300

    def _invoke(self, spec: str, workdir: str) -> dict:
        try:
            proc = subprocess.run(
                [
                    "aider",
                    "--model", self.spec.model,
                    "--message", spec,
                    "--yes",
                    "--no-auto-commits",
                    "--no-show-model-warnings",
                    "--max-chat-history-tokens", "4000",
                ],
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=self.INVOKE_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired:
            return {"artifacts": {"aider_stdout": f"[timed out after {self.INVOKE_TIMEOUT_S}s]"}}
        combined = proc.stdout + proc.stderr
        tokens_in, tokens_out = _parse_tokens(combined)
        return {
            "tokens_in": tokens_in,
            "tokens_out": tokens_out,
            "cost_usd": _parse_cost(combined),
            "artifacts": {"aider_stdout": proc.stdout},
        }


def _parse_tokens(text: str) -> tuple[Optional[int], Optional[int]]:
    m = re.search(
        r"Tokens:\s*([\d,.]+)k?\s*sent,\s*([\d,.]+)k?\s*received",
        text,
        re.IGNORECASE,
    )
    if not m:
        return None, None
    return _parse_k(m.group(1)), _parse_k(m.group(2))


def _parse_cost(text: str) -> Optional[float]:
    m = re.search(r"Cost:\s*\$([\d.]+)\s*message", text, re.IGNORECASE)
    return float(m.group(1)) if m else None


def _parse_k(s: str) -> int:
    s = s.replace(",", "")
    if s.endswith(("k", "K")):
        return int(float(s[:-1]) * 1000)
    return int(float(s))
