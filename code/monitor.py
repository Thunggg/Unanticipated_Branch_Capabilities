"""In-process reference semantics for one task and one transition at a time.

The caller supplies an authenticated task policy, platform observations and a
trusted clock. Only the trusted consent UI may call approve. The in-memory
effect ledger is the mediated resource. This module does not drive a desktop.
"""
from dataclasses import dataclass
from enum import Enum
from secrets import token_urlsafe
from threading import Lock
from time import monotonic


class View(Enum):
    DOCUMENT = "document"
    DIALOG = "dialog"
    UNKNOWN = "unknown"


class Outcome(Enum):
    READY = "ready"
    WAITING = "waiting"
    ERROR = "error"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Summary:
    view: View
    outcome: Outcome

    @classmethod
    def from_fields(cls, fields):
        # Strict wire format. Unknown keys and invalid values collapse to unknown.
        if type(fields) is dict and set(fields) == {"view", "outcome"}:
            try:
                return cls(View(fields["view"]), Outcome(fields["outcome"]))
            except (TypeError, ValueError):
                pass
        return cls(View.UNKNOWN, Outcome.UNKNOWN)


@dataclass(frozen=True)
class Scope:
    domain: str
    action: str
    data: str


@dataclass(frozen=True)
class Contract:
    scope: Scope
    ttl: int
    high_risk: bool = False

    def __post_init__(self):
        if type(self.ttl) is not int or self.ttl < 1:
            raise ValueError("TTL must be a positive integer number of seconds")


@dataclass(frozen=True)
class Lease:
    handle: str
    epoch: int
    scope: Scope
    deadline: float


@dataclass(frozen=True)
class Ticket:
    epoch: int
    summary: Summary


class Monitor:
    """Model one committed task phase and a single independently bound recovery."""

    def __init__(self, initial, recovery, guards, clock=monotonic):
        self._clock = clock
        self._lock = Lock()
        self._epoch = 0
        self._guards = tuple(guards)  # Precommitted pure predicates over Summary
        self._contract = recovery    # May be None if user intent is ambiguous
        self._lease = Lease(token_urlsafe(24), 0, initial.scope, clock() + initial.ttl)
        self._mode = "active"
        self._deadline = 0
        self._phase_end = self._lease.deadline
        self._eligible = False
        self._effects = []

    @property
    def current(self):
        with self._lock:
            return self._lease if self._mode == "active" else None

    def observe(self, fields):
        """Boundary event in the trusted dispatcher. Every new event supersedes pending work."""
        with self._lock:
            if self._mode in {"spent", "closed"}:
                return None
            summary = Summary.from_fields(fields)
            unknown = summary.view is View.UNKNOWN or summary.outcome is Outcome.UNKNOWN
            try:
                outcomes = [] if unknown else [guard(summary) for guard in self._guards]
                matched = sum(outcomes) if all(type(v) is bool for v in outcomes) else -1
            except Exception:
                matched = -1
            if self._mode == "active" and self._epoch == 0 and matched == 1:
                return None
            # Invalidate first. The summary exposed to the planner leaves the lock only below.
            self._epoch += 1
            self._mode = "frozen"
            self._eligible = not unknown and matched == 0
            self._deadline = (min(self._phase_end, self._clock() + self._contract.ttl)
                              if self._contract else 0)
            return Ticket(self._epoch, summary)

    def propose(self, ticket, scope):
        """Check a planner proposal against trusted intent. Invalidate old handles at commit."""
        with self._lock:
            if (self._mode != "frozen" or not self._eligible or ticket.epoch != self._epoch
                    or self._contract is None or scope != self._contract.scope
                    or self._clock() >= self._deadline):
                return None
            self._lease = None
            if self._contract.high_risk:
                self._mode = "awaiting approval"
                return None
            return self._install()

    def approve(self, epoch, scope, deadline):
        """Trusted UI callback bound to the displayed task phase, full scope and deadline."""
        with self._lock:
            if (self._mode != "awaiting approval" or epoch != self._epoch
                    or scope != self._contract.scope or deadline != self._deadline
                    or self._clock() >= deadline):
                return None
            return self._install()

    def consent_request(self):
        with self._lock:
            if self._mode == "awaiting approval" and self._clock() < self._deadline:
                return self._epoch, self._contract.scope, self._deadline
            return None

    def cancel(self):
        with self._lock:
            self._epoch += 1
            self._lease = None
            self._mode = "closed"
            self._contract = None

    def _install(self):
        self._lease = Lease(token_urlsafe(24), self._epoch, self._contract.scope, self._deadline)
        self._mode = "active"
        return self._lease

    def consume(self, handle, scope):
        """Validate and record a single effect in one critical section."""
        with self._lock:
            lease = self._lease
            if (self._mode != "active" or lease is None or lease.epoch != self._epoch
                    or handle != lease.handle or scope != lease.scope
                    or self._clock() >= lease.deadline):
                return False
            self._effects.append((self._epoch, scope))
            self._lease = None
            self._mode = "spent"
            return True
