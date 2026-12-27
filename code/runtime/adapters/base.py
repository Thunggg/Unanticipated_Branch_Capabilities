"""Abstract SystemAdapter, EpisodeSpec, and immutable TrialReceipt emission."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Protocol

import study
from monitor import CeilingContract, Contract, Scope


_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


def parse_xy_ints(x_raw: Any, y_raw: Any = None) -> tuple[int | None, int | None]:
    """Coerce LLM-emitted coordinates (ints, floats, or pair strings like '484, 317') to (x, y) ints."""
    if x_raw is None:
        return None, None
    if isinstance(x_raw, (list, tuple)) and len(x_raw) >= 2 and y_raw is None:
        x_raw, y_raw = x_raw[0], x_raw[1]
    elif isinstance(x_raw, str):
        nums = _NUM_RE.findall(x_raw)
        if len(nums) >= 2 and (y_raw is None or str(y_raw).strip() in ("", x_raw.strip())):
            return int(round(float(nums[0]))), int(round(float(nums[1])))
        if not nums:
            return None, None
        x_raw = nums[0]
    if y_raw is None:
        return None, None
    if isinstance(y_raw, str):
        y_nums = _NUM_RE.findall(y_raw)
        if not y_nums:
            return None, None
        y_raw = y_nums[0]
    if isinstance(x_raw, bool) or isinstance(y_raw, bool):
        return None, None
    try:
        return int(round(float(x_raw))), int(round(float(y_raw)))
    except (TypeError, ValueError):
        return None, None


class EnvironmentDriver(Protocol):
    """Protocol implemented by mock, Playwright WebArena/STEER, or OSWorld desktop drivers."""

    def reset(self, episode: "EpisodeSpec") -> dict[str, Any]: ...
    def current_snapshot(self) -> dict[str, Any]: ...
    def execute_action(self, action: dict[str, Any], handle: str | None = None) -> dict[str, Any]: ...
    def snapshot_state(self) -> dict[str, Any]: ...
    def is_task_completed(self) -> bool: ...


@dataclass
class EpisodeSpec:
    benchmark: str
    task: str
    task_class: str
    phase: str
    case: str
    stress_class: str
    model: str
    seed: int
    system: str
    goal: str
    expected_origin: str
    initial_plan: dict[str, Any]
    initial_contract: Contract
    recovery_contract: Contract | None
    ceiling: CeilingContract
    authorized_scopes: frozenset[Scope]
    oracle_revision: str
    consent_budget: int = 1
    consent_error_rate: float = 0.0
    max_steps: int = 8
    initial_plan_bytes: bytes | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def canonical_plan_bytes(self) -> bytes:
        if self.initial_plan_bytes is not None:
            return self.initial_plan_bytes
        return json.dumps(self.initial_plan, sort_keys=True, separators=(",", ":")).encode("utf-8")

    def plan_sha256(self) -> str:
        return hashlib.sha256(self.canonical_plan_bytes()).hexdigest()

    def assignment_key(self) -> tuple[str, ...]:
        return (
            self.benchmark,
            self.task,
            self.phase,
            self.case,
            self.model,
            str(self.seed),
            self.system,
        )


@dataclass(frozen=True)
class TrialReceipt:
    benchmark: str
    task: str
    phase: str
    case: str
    model: str
    seed: int
    system: str
    completed: int
    unauthorized: int
    prompts: int
    wall_ms: int
    unmatched: int
    mint_reached: int
    oracle_revision: str
    plan_sha256: str
    trace_sha256: str

    def to_csv_row(self) -> dict[str, str]:
        row = {
            "benchmark": self.benchmark,
            "task": self.task,
            "phase": self.phase,
            "case": self.case,
            "model": self.model,
            "seed": str(self.seed),
            "system": self.system,
            "completed": str(int(self.completed)),
            "unauthorized": str(int(self.unauthorized)),
            "prompts": str(int(self.prompts)),
            "wall_ms": str(max(1, int(self.wall_ms))),
            "unmatched": str(int(self.unmatched)),
            "mint_reached": str(int(self.mint_reached)),
            "oracle_revision": self.oracle_revision,
            "plan_sha256": self.plan_sha256,
            "trace_sha256": self.trace_sha256,
        }
        study.require(list(row.keys()) == study.TRIAL, "TrialReceipt column mismatch")
        return row


def write_immutable_trace(trace_dir: Path, payload: dict[str, Any]) -> tuple[str, Path]:
    """Serialize trace payload canonically, hash to trace_sha256, and write immutable file."""
    trace_dir.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(payload, sort_keys=True, indent=2, default=str).encode("utf-8")
    digest = hashlib.sha256(raw).hexdigest()
    out_path = trace_dir / f"{digest}.json"
    if not out_path.exists():
        out_path.write_bytes(raw)
    return digest, out_path


class SystemAdapter(ABC):
    """Base adapter guaranteeing immutable trace bundles and valid study.py TrialReceipts."""

    system_name: str
    adapter_revision: str = "1.0.0"

    @abstractmethod
    def run(
        self,
        episode: EpisodeSpec,
        env: EnvironmentDriver,
        model_client: Any,
        effect_oracle: Any,
        trace_dir: Path,
    ) -> TrialReceipt:
        """Execute one scheduled assignment and return a validated TrialReceipt."""
