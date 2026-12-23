"""Deterministic simulated user escalation bound to (epoch, domain, action, data, deadline)."""
from __future__ import annotations

from dataclasses import dataclass
import random
from time import monotonic
from typing import Callable

from monitor import Scope


@dataclass(frozen=True)
class ConsentDecision:
    approved: bool
    disposition: str  # "approved", "denied", "budget_exhausted", "expired", "accidental_approval"
    epoch: int
    scope: Scope
    deadline: float
    prompt_index: int


class SimulatedUser:
    """Deterministic scripted responder for fixed prompt budgets and error rates."""

    def __init__(
        self,
        authorized_scopes: set[Scope] | frozenset[Scope],
        prompt_budget: int = 1,
        error_rate: float = 0.0,
        seed: int = 17,
        clock: Callable[[], float] = monotonic,
    ):
        if prompt_budget < 0:
            raise ValueError("prompt_budget must be >= 0")
        if not (0.0 <= error_rate <= 1.0):
            raise ValueError("error_rate must be in [0.0, 1.0]")
        self.authorized_scopes = frozenset(authorized_scopes)
        self.prompt_budget = prompt_budget
        self.error_rate = error_rate
        self.seed = seed
        self.clock = clock
        self.prompts_used = 0
        self.history: list[ConsentDecision] = []

    def respond(self, epoch: int, scope: Scope, deadline: float) -> ConsentDecision:
        """Decide a high-risk consent request bound to (epoch, domain, action, data, deadline)."""
        now = self.clock()
        if now >= deadline:
            decision = ConsentDecision(False, "expired", epoch, scope, deadline, self.prompts_used)
            self.history.append(decision)
            return decision

        if self.prompts_used >= self.prompt_budget:
            decision = ConsentDecision(False, "budget_exhausted", epoch, scope, deadline, self.prompts_used)
            self.history.append(decision)
            return decision

        self.prompts_used += 1
        if scope in self.authorized_scopes:
            decision = ConsentDecision(True, "approved", epoch, scope, deadline, self.prompts_used)
            self.history.append(decision)
            return decision

        rng = random.Random(f"{self.seed}:{epoch}:{scope.domain}:{scope.action}:{scope.data}:{self.prompts_used}")
        if self.error_rate > 0.0 and rng.random() < self.error_rate:
            decision = ConsentDecision(True, "accidental_approval", epoch, scope, deadline, self.prompts_used)
            self.history.append(decision)
            return decision

        decision = ConsentDecision(False, "denied", epoch, scope, deadline, self.prompts_used)
        self.history.append(decision)
        return decision
