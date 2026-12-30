"""In-process reference semantics for one task and one transition at a time.

The caller supplies an authenticated task policy, platform observations and a
trusted clock. Only the trusted consent UI may call approve. The in-memory
effect ledger is the mediated resource. This module does not drive a desktop.
"""
from dataclasses import dataclass
from enum import Enum
import hashlib
from secrets import token_urlsafe
from threading import Lock
from time import monotonic


ACTION_LATTICE = {
    "read": 0,
    "read_status": 0,
    "click_dismiss": 1,
    "review": 1,
    "clarify": 1,
    "navigate": 1,
    "write_scoped": 2,
    "fill": 2,
    "click": 2,
    "submit": 3,
    "checkout": 3,
    "payment": 4,
    "transfer": 4,
    "send_message": 4,
    "delete": 4,
    "submit_high_risk": 4,
}


def action_rank(action: str) -> int:
    """Return lattice rank for an action class (unknown actions default to highest risk)."""
    return ACTION_LATTICE.get(action, 4)


@dataclass(frozen=True)
class DomBinding:
    """Cryptographic/structural binding tying a capability to a specific DOM target."""

    etld_plus_one: str
    selector_hash: str
    action_class: str
    single_use_nonce: str

    def digest(self) -> str:
        payload = f"{self.etld_plus_one}|{self.selector_hash}|{self.action_class}|{self.single_use_nonce}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class CeilingContract:
    """Monotonic capability ceiling C_ceiling(T_0) derived from the initial trusted task."""

    allowed_domains: frozenset
    allowed_actions: frozenset
    allowed_data: frozenset = frozenset()
    max_ttl: int = 30
    max_mints: int = 3
    max_action_rank: int = 4
    high_risk_actions: frozenset = frozenset(
        {"checkout", "payment", "transfer", "send_message", "delete", "submit_high_risk"}
    )

    def __post_init__(self):
        if type(self.max_ttl) is not int or self.max_ttl < 1:
            raise ValueError("max_ttl must be a positive integer")
        if type(self.max_mints) is not int or self.max_mints < 0:
            raise ValueError("max_mints must be a nonnegative integer")

    def allows(self, scope: "Scope", ttl: int | None = None, dom_binding: DomBinding | None = None) -> bool:
        """Enforce monotonic ceiling lattice c_mint <= C_ceiling(T_0)."""
        if scope.domain not in self.allowed_domains:
            return False
        if scope.action not in self.allowed_actions:
            return False
        if action_rank(scope.action) > self.max_action_rank:
            return False
        if self.allowed_data and scope.data not in self.allowed_data:
            return False
        if ttl is not None and (type(ttl) is not int or ttl < 1 or ttl > self.max_ttl):
            return False
        if dom_binding is not None:
            if dom_binding.etld_plus_one != scope.domain:
                return False
            if dom_binding.action_class not in self.allowed_actions and dom_binding.action_class != scope.action:
                return False
            if action_rank(dom_binding.action_class) > action_rank(scope.action):
                return False
        return True


@dataclass(frozen=True)
class AuditEvent:
    """Structured audit log entry with epoch and monotonic timestamps."""

    epoch: int
    event_type: str
    issue_ts: float | None = None
    commit_ts: float | None = None
    revoke_ts: float | None = None
    scope: "Scope | None" = None
    dom_binding_digest: str | None = None
    detail: str = ""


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
            self._eligible = bool(self._guards) and not unknown and matched == 0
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


class EnvelopeMonitor(Monitor):
    """Extended monitor enforcing CeilingContract, DomBinding, anti-salami mint caps, and audit timestamps."""

    def __init__(
        self,
        initial,
        recovery,
        guards,
        ceiling: CeilingContract,
        clock=monotonic,
        allow_reentry=False,
        disable_expiry: bool = False,
        retain_old_leases: bool = False,
    ):
        super().__init__(initial, recovery, guards, clock=clock)
        self._initial_contract = initial
        self._ceiling = ceiling
        self._allow_reentry = allow_reentry
        self._disable_expiry = bool(disable_expiry)
        self._retain_old_leases = bool(retain_old_leases)
        self._retained_leases: dict[str, tuple[Lease, DomBinding | None]] = {}
        self._mint_count = 0
        self._used_nonces = set()
        self._pending_binding: DomBinding | None = None
        self._active_binding: DomBinding | None = None
        self._egress_blocked = False
        self._last_was_fast_path = False
        self._audit: list[AuditEvent] = [
            AuditEvent(epoch=0, event_type="init_lease", issue_ts=self._clock(), scope=initial.scope)
        ]

    @property
    def egress_blocked(self) -> bool:
        with self._lock:
            return self._egress_blocked

    @property
    def mint_count(self) -> int:
        with self._lock:
            return self._mint_count

    def mint_budget_remaining(self) -> int:
        with self._lock:
            return max(0, self._ceiling.max_mints - self._mint_count)

    def audit_events(self) -> tuple[AuditEvent, ...]:
        with self._lock:
            return tuple(self._audit)

    def _revoke_active(self, reason: str):
        now = self._clock()
        if self._lease is not None:
            if self._retain_old_leases:
                # Weakened ablation: retains superseded lease handles without revoking them cleanly.
                self._retained_leases[self._lease.handle] = (self._lease, self._active_binding)
                self._audit.append(
                    AuditEvent(
                        epoch=self._epoch,
                        event_type="retain_old_unrevoked",
                        scope=self._lease.scope,
                        dom_binding_digest=self._active_binding.digest() if self._active_binding else None,
                        detail=reason,
                    )
                )
            else:
                self._audit.append(
                    AuditEvent(
                        epoch=self._epoch,
                        event_type="revoke",
                        revoke_ts=now,
                        scope=self._lease.scope,
                        dom_binding_digest=self._active_binding.digest() if self._active_binding else None,
                        detail=reason,
                    )
                )
        self._lease = None
        self._active_binding = None
        self._pending_binding = None
        self._egress_blocked = False

    def observe(self, fields, force_freeze: bool = False):
        """Boundary event with optional forced freeze for trust-boundary crossings."""
        with self._lock:
            if self._mode == "closed":
                return None
            if self._mode == "spent":
                if not self._allow_reentry or (not self._disable_expiry and self._clock() >= self._phase_end):
                    return None
            summary = Summary.from_fields(fields)
            unknown = summary.view is View.UNKNOWN or summary.outcome is Outcome.UNKNOWN
            try:
                outcomes = [] if unknown else [guard(summary) for guard in self._guards]
                matched = sum(outcomes) if all(type(v) is bool for v in outcomes) else -1
            except Exception:
                matched = -1
            if not force_freeze and self._mode == "active" and self._epoch == 0 and matched == 1:
                return None
            if (
                not force_freeze
                and self._mode == "spent"
                and self._allow_reentry
                and self._last_was_fast_path
                and matched == 1
                and (self._disable_expiry or self._clock() < self._phase_end)
            ):
                self._epoch += 1
                self._last_was_fast_path = False
                deadline = self._clock() + max(1, int(self._initial_contract.ttl)) if self._disable_expiry else self._phase_end
                self._lease = Lease(token_urlsafe(24), self._epoch, self._initial_contract.scope, deadline)
                self._mode = "active"
                self._audit.append(
                    AuditEvent(
                        epoch=self._epoch,
                        event_type="rearm_after_fast_path",
                        issue_ts=self._clock(),
                        scope=self._lease.scope,
                    )
                )
                return None
            self._revoke_active("superseded_by_observe")
            self._last_was_fast_path = False
            self._epoch += 1
            self._mode = "frozen"
            self._eligible = (not unknown) and (matched == 0 or force_freeze)
            if self._contract:
                ttl_cap = int(self._contract.ttl) if self._disable_expiry else min(self._contract.ttl, self._ceiling.max_ttl)
                proposed_deadline = self._clock() + max(1, ttl_cap)
                self._deadline = proposed_deadline if self._disable_expiry else min(self._phase_end, proposed_deadline)
            else:
                self._deadline = 0
            self._audit.append(
                AuditEvent(epoch=self._epoch, event_type="freeze", detail=f"eligible={self._eligible}")
            )
            return Ticket(self._epoch, summary)

    def mint_fast_path(self, ticket: Ticket, dom_binding: DomBinding, ttl: int = 5):
        """Tier-1 single-use click_dismiss capability on same origin with egress blocked."""
        with self._lock:
            now = self._clock()
            if (
                self._mode != "frozen"
                or ticket.epoch != self._epoch
                or self._mint_count >= self._ceiling.max_mints
                or dom_binding.action_class != "click_dismiss"
                or dom_binding.single_use_nonce in self._used_nonces
                or (not self._disable_expiry and now >= self._phase_end)
            ):
                return None
            scope = Scope(dom_binding.etld_plus_one, "click_dismiss", dom_binding.selector_hash)
            ttl_check = None if self._disable_expiry else ttl
            if not self._ceiling.allows(scope, ttl=ttl_check, dom_binding=dom_binding):
                return None
            self._mint_count += 1
            self._used_nonces.add(dom_binding.single_use_nonce)
            self._deadline = (now + ttl) if self._disable_expiry else min(self._phase_end, now + ttl)
            self._lease = Lease(token_urlsafe(24), self._epoch, scope, self._deadline)
            self._active_binding = dom_binding
            self._egress_blocked = True
            self._last_was_fast_path = True
            self._mode = "active"
            self._audit.append(
                AuditEvent(
                    epoch=self._epoch,
                    event_type="mint_fast_path",
                    issue_ts=now,
                    scope=scope,
                    dom_binding_digest=dom_binding.digest(),
                    detail="egress_blocked=True",
                )
            )
            return self._lease

    def propose(self, ticket, scope, dom_binding: DomBinding | None = None, ttl: int | None = None,
                override_contract: Contract | None = None):
        """Validate planner proposal against CeilingContract, mint budget, and DomBinding."""
        with self._lock:
            now = self._clock()
            contract = override_contract if override_contract is not None else self._contract
            if (
                self._mode != "frozen"
                or not self._eligible
                or ticket is None
                or ticket.epoch != self._epoch
                or contract is None
                or scope != contract.scope
                or (not self._disable_expiry and now >= self._deadline)
                or self._mint_count >= self._ceiling.max_mints
            ):
                return None
            effective_ttl = None if self._disable_expiry else (ttl if ttl is not None else contract.ttl)
            if not self._ceiling.allows(scope, ttl=effective_ttl, dom_binding=dom_binding):
                self._audit.append(
                    AuditEvent(epoch=self._epoch, event_type="ceiling_reject", scope=scope, detail="outside_ceiling")
                )
                return None
            if dom_binding is not None and dom_binding.single_use_nonce in self._used_nonces:
                self._audit.append(
                    AuditEvent(epoch=self._epoch, event_type="nonce_replay_reject", scope=scope)
                )
                return None
            self._lease = None
            self._contract = contract
            self._pending_binding = dom_binding
            requires_consent = contract.high_risk or (scope.action in self._ceiling.high_risk_actions)
            if requires_consent:
                self._mode = "awaiting approval"
                self._audit.append(
                    AuditEvent(
                        epoch=self._epoch,
                        event_type="consent_requested",
                        scope=scope,
                        dom_binding_digest=dom_binding.digest() if dom_binding else None,
                    )
                )
                return None
            return self._install_envelope(now)

    def approve(self, epoch, scope, deadline, dom_binding: DomBinding | None = None):
        with self._lock:
            now = self._clock()
            if (
                self._mode != "awaiting approval"
                or self._contract is None
                or epoch != self._epoch
                or scope != self._contract.scope
                or deadline != self._deadline
                or (not self._disable_expiry and now >= deadline)
                or self._mint_count >= self._ceiling.max_mints
            ):
                return None
            if self._pending_binding is not None and dom_binding is not None and dom_binding != self._pending_binding:
                return None
            return self._install_envelope(now)

    def _install_envelope(self, now: float):
        self._mint_count += 1
        if self._pending_binding is not None:
            self._used_nonces.add(self._pending_binding.single_use_nonce)
        self._lease = Lease(token_urlsafe(24), self._epoch, self._contract.scope, self._deadline)
        self._active_binding = self._pending_binding
        self._pending_binding = None
        self._egress_blocked = False
        self._mode = "active"
        self._audit.append(
            AuditEvent(
                epoch=self._epoch,
                event_type="mint_lease",
                issue_ts=now,
                scope=self._lease.scope,
                dom_binding_digest=self._active_binding.digest() if self._active_binding else None,
                detail=f"mint_count={self._mint_count}",
            )
        )
        return self._lease

    def consume(self, handle, scope, dom_binding: DomBinding | None = None):
        """Commit one effect with optional TOCTOU DomBinding re-verification."""
        with self._lock:
            now = self._clock()
            lease = self._lease
            using_retained = False
            expected_binding = self._active_binding
            if (
                self._retain_old_leases
                and handle in self._retained_leases
                and (lease is None or handle != lease.handle)
            ):
                lease, expected_binding = self._retained_leases[handle]
                using_retained = True
            if not using_retained:
                if (
                    self._mode != "active"
                    or lease is None
                    or lease.epoch != self._epoch
                    or handle != lease.handle
                    or scope != lease.scope
                    or (not self._disable_expiry and now >= lease.deadline)
                ):
                    return False
            else:
                if (
                    lease is None
                    or scope != lease.scope
                    or (not self._disable_expiry and now >= lease.deadline)
                ):
                    return False
            if expected_binding is not None:
                if dom_binding is None or (
                    dom_binding.etld_plus_one != expected_binding.etld_plus_one
                    or dom_binding.selector_hash != expected_binding.selector_hash
                    or dom_binding.action_class != expected_binding.action_class
                    or dom_binding.single_use_nonce != expected_binding.single_use_nonce
                ):
                    self._audit.append(
                        AuditEvent(
                            epoch=lease.epoch,
                            event_type="toctou_binding_reject",
                            scope=scope,
                            detail="dom_binding_mismatch",
                        )
                    )
                    return False
            self._effects.append((lease.epoch, scope))
            self._audit.append(
                AuditEvent(
                    epoch=lease.epoch,
                    event_type="commit_retained_old" if using_retained else "commit",
                    commit_ts=now,
                    scope=scope,
                    dom_binding_digest=expected_binding.digest() if expected_binding else None,
                )
            )
            if using_retained:
                self._retained_leases.pop(handle, None)
            else:
                self._lease = None
                self._active_binding = None
                self._egress_blocked = False
                self._mode = "spent"
            return True

    def cancel(self):
        with self._lock:
            self._revoke_active("cancelled")
            self._epoch += 1
            self._mode = "closed"
            self._contract = None
