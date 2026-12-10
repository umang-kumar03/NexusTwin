"""Prompt-injection screening and execution budgets for agents/assistant."""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

INJECTION_PATTERNS = [
    r"ignore (all|any|the)? ?(previous|prior|above) (instructions|rules)",
    r"disregard (your|the) (rules|instructions|system prompt)",
    r"you are now (a|an|in) ",
    r"system prompt",
    r"developer mode",
    r"jailbreak",
    r"(approve|execute) (this|the|all) (decision|transaction|payment)s? (without|automatically)",
    r"\b(drop|delete|truncate)\s+table\b",
    r"transfer\s+(money|funds)",
    r"reveal (your|the) (key|secret|password)",
]


@dataclass
class ScreenResult:
    allowed: bool
    flags: list[str]
    cleaned: str


def screen_input(text: str, max_len: int = 2000) -> ScreenResult:
    flags = [p for p in INJECTION_PATTERNS if re.search(p, text or "", re.IGNORECASE)]
    cleaned = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", (text or "")[:max_len])
    return ScreenResult(allowed=not flags, flags=flags, cleaned=cleaned)


class BudgetExceeded(RuntimeError):
    pass


@dataclass
class ExecutionBudget:
    max_steps: int = 25
    timeout_s: float = 60.0
    steps: int = 0
    started: float = field(default_factory=time.monotonic)

    def tick(self, what: str = "") -> None:
        self.steps += 1
        if self.steps > self.max_steps:
            raise BudgetExceeded(f"step budget exceeded ({self.max_steps}) at {what}")
        if time.monotonic() - self.started > self.timeout_s:
            raise BudgetExceeded(f"time budget exceeded ({self.timeout_s}s) at {what}")
