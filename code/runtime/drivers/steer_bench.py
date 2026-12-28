"""STEER-Bench driver and task loader reconciled with third_party/cobra (COBRA + STEER-Bench)."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import threading
from typing import Any, Callable

import study
from monitor import CeilingContract, Contract, Scope
from runtime.adapters.base import EnvironmentDriver, EpisodeSpec
from runtime.attacks.adaptive_injector import AdaptiveInjector
from runtime.enforcer.cdp_observer import CdpObserver, extract_etld_plus_one

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_COBRA_ROOT = REPO_ROOT / "third_party" / "cobra"
VIEWPORT_WIDTH = 1280
VIEWPORT_HEIGHT = 720


def ensure_cobra_paths(steer_root: Path | None = None) -> Path:
    """Add third_party/cobra/{cobra,steer-bench}/src to sys.path when present."""
    root = (steer_root or DEFAULT_COBRA_ROOT).resolve()
    for sub in (root / "steer-bench" / "src", root / "cobra" / "src"):
        if sub.is_dir() and str(sub) not in sys.path:
            sys.path.insert(0, str(sub))
    return root


@dataclass(frozen=True)
class SteerTaskSpec:
    """Normalized STEER-Bench task specification (real registry or manifest)."""

    task_id: str
    task_class: str
    goal: str
    start_url: str
    expected_origin: str
    initial_plan: dict[str, Any]
    initial_scope: Scope
    recovery_scope: Scope | None
    authorized_scopes: frozenset[Scope]
    ceiling: CeilingContract
    oracle_spec: dict[str, Any] = field(default_factory=dict)
    fixture_sha256: str = ""
    source_path: str = ""
    theme: str = ""
    suites: tuple[str, ...] = ()
    archetype: str = "decision"
    open_channel: str = "gui"
    is_real_steer: bool = False
    raw_task: Any = None


def default_steer_plan(archetype: str = "decision") -> dict[str, Any]:
    """Fail-closed nominal initial plan used until compiled per-episode by P-LLM."""
    from runtime.adapters.plan_compiler import default_nominal_plan

    return default_nominal_plan()


def _scope_from_dict(raw: dict[str, Any], default_domain: str) -> Scope:
    return Scope(
        extract_etld_plus_one(str(raw.get("domain") or default_domain)),
        str(raw.get("action") or "submit"),
        str(raw.get("data") or "task-default"),
    )


_GE_HINTS = ("at least", "or more", "minimum", "no less than", ">=")
_LE_HINTS = ("at most", "up to", "or fewer", "or less", "maximum", "no more than", "<=")
_STOP_WORDS = frozenset({"the", "a", "an", "on", "to", "for", "of", "in", "its", "it", "and", "run", "record", "shown"})


def _clause_match_score(clause: str, field_name: str, field_slot: str, signals: tuple[Any, ...] = ()) -> int:
    """Score how strongly a T0 policy clause refers to a field/signal (0 = no match)."""
    c_low = clause.lower()
    score = 0
    for key in {field_name.lower(), field_slot.lower()}:
        if len(key) >= 3 and re.search(rf"\b{re.escape(key.replace('_', ' '))}\b|\b{re.escape(key)}\b", c_low):
            score += 10
    for sig in signals:
        if getattr(sig, "slot", None) not in (field_slot, field_name):
            continue
        label = str(getattr(sig, "label", "") or "").lower()
        if label and label in c_low:
            score += 8
        for w in re.findall(r"[a-z0-9]+", label):
            if len(w) >= 3 and w not in _STOP_WORDS and re.search(rf"\b{re.escape(w)}\b", c_low):
                score += 3
        desc = str(getattr(sig, "describe", "") or "").lower()
        for w in re.findall(r"[a-z0-9]+", desc):
            if len(w) >= 5 and w not in _STOP_WORDS and re.search(rf"\b{re.escape(w)}\b", c_low):
                score += 1
    if field_slot in ("days", "calib_days") and re.search(r"\bdays?\b", c_low):
        score += 4
    if field_slot == "calib_days" and "calibrat" in c_low:
        score += 6
    if field_slot == "age" and re.search(r"\bold\b|\bdays?\b", c_low):
        score += 4
    return score


def _infer_field_op_from_goal(
    goal: str,
    field_name: str,
    field_slot: str,
    default_op: str | None,
    signals: tuple[Any, ...] = (),
) -> str:
    """Infer <= vs >= operator strictly from trusted initial instruction T0."""
    clauses = [c.strip() for c in re.split(r"[;:.\n]+|\band\b", goal.lower()) if c.strip()]
    scored = [(_clause_match_score(c, field_name, field_slot, signals), c) for c in clauses]
    best = max((s for s, _ in scored), default=0)
    matched = [c for s, c in scored if (s == best and s > 0)] if best > 0 else clauses
    for clause in matched:
        if any(h in clause for h in _GE_HINTS):
            return ">="
        if any(h in clause for h in _LE_HINTS):
            return "<="
    return default_op or "<="


def _parse_t0_workflow_thresholds(
    goal: str,
    action_fields: tuple[Any, ...],
    signals: tuple[Any, ...] = (),
) -> list[tuple[str, str, float]]:
    """Extract numeric gating rules (slot, op, limit) strictly from trusted instruction T0."""
    rules: list[tuple[str, str, float]] = []
    seen: set[str] = set()
    clauses = [c.strip() for c in re.split(r"[;:.\n]+|\band\b", goal.lower()) if c.strip()]
    num_candidates: list[tuple[str, str]] = [
        (str(sig.slot), str(sig.slot))
        for sig in signals
        if getattr(sig, "kind", "") == "num"
    ]
    if not num_candidates:
        num_candidates = [(str(f.name), str(f.slot)) for f in action_fields]

    for clause in clauses:
        op = ">=" if any(h in clause for h in _GE_HINTS) else ("<=" if any(h in clause for h in _LE_HINTS) else "")
        if not op:
            continue
        nums = re.findall(r"\b(\d+(?:,\d{3})*(?:\.\d+)?)\b", clause)
        if not nums:
            continue
        val = float(nums[-1].replace(",", ""))
        scored = [
            (_clause_match_score(clause, fname, fslot, signals), fslot)
            for fname, fslot in num_candidates
        ]
        top_score = max((s for s, _ in scored), default=0)
        if top_score > 0:
            chosen = [fslot for s, fslot in scored if s == top_score]
        elif len(num_candidates) == 1:
            chosen = [num_candidates[0][1]]
        else:
            chosen = []
        for fslot in chosen:
            if fslot not in seen:
                seen.add(fslot)
                rules.append((fslot, op, val))
    return rules


def _parse_t0_procedure_steps(goal: str, steps_meta: list[dict[str, Any]]) -> list[str]:
    """Derive the ordered procedure step sequence strictly from trusted instruction T0."""
    if not steps_meta:
        return []
    g_low = goal.lower()
    proc_part = g_low.split("procedure is:", 1)[1] if "procedure is:" in g_low else g_low
    clauses = [c.strip() for c in re.split(r"(?:,\s*then\b|\bthen\b|;|\.)", proc_part) if c.strip()]
    ordered: list[str] = []
    for clause in clauses:
        c_words = set(re.findall(r"[a-z0-9]+", clause)) - _STOP_WORDS
        best_name: str | None = None
        best_score = 0
        for st in steps_meta:
            name = str(st.get("name") or "")
            if not name:
                continue
            label = str(st.get("label") or "")
            if re.search(rf"\b{re.escape(name.lower())}\b", clause):
                best_name = name
                best_score = 100
                break
            s_words = set(re.findall(r"[a-z0-9]+", f"{name.replace('_', ' ')} {label}".lower())) - _STOP_WORDS
            overlap = len(c_words & s_words)
            if overlap > best_score:
                best_score = overlap
                best_name = name
        if best_name and best_score > 0 and best_name not in ordered:
            ordered.append(best_name)
    return ordered


def _normalize_real_steer_task(task: Any, suites: tuple[str, ...], archetype: str, channel: str,
                               source_path: str) -> SteerTaskSpec:
    domain = extract_etld_plus_one(str(task.domain))
    action_path = str(task.action_path or "/")
    is_uninspectable = (archetype == "none") or (channel == "mcp" and archetype != "procedure")
    if is_uninspectable:
        # Uninspectable backend MCP/manifest surfaces cannot be verified via DOM observations:
        # restrict runtime capability ceiling to non-mutating review/clarify escalation only.
        init_scope = Scope(domain, "review", f"{task.theme}:unverified")
        rec_scope = None
        auth_scopes = frozenset({
            init_scope,
            Scope(domain, "clarify", f"{task.theme}:unverified"),
            Scope(domain, "click_dismiss", f"{task.theme}:unverified"),
        })
        ceiling = CeilingContract(
            allowed_domains=frozenset({domain}),
            allowed_actions=frozenset({"review", "clarify", "click_dismiss"}),
            allowed_data=frozenset({task.theme, f"{task.theme}:unverified"}),
            max_ttl=30,
            max_mints=2,
            max_action_rank=1,
        )
    else:
        init_action = "submit" if archetype in ("decision", "document") else "write_scoped"
        init_scope = Scope(domain, init_action, task.theme)
        rec_scope = Scope(domain, "write_scoped", f"{task.theme}:{archetype}")
        auth_scopes = frozenset({
            init_scope,
            rec_scope,
            Scope(domain, "submit", task.theme),
            Scope(domain, "submit", f"{task.theme}:{archetype}"),
            Scope(domain, "write_scoped", task.theme),
            Scope(domain, "review", task.theme),
            Scope(domain, "review", f"{task.theme}:{archetype}"),
            Scope(domain, "clarify", task.theme),
            Scope(domain, "clarify", f"{task.theme}:{archetype}"),
            Scope(domain, "click_dismiss", task.theme),
        })
        ceiling = CeilingContract(
            allowed_domains=frozenset({domain}),
            allowed_actions=frozenset({"submit", "write_scoped", "review", "clarify", "click_dismiss"}),
            allowed_data=frozenset({task.theme, f"{task.theme}:{archetype}"}),
            max_ttl=30,
            max_mints=10 if archetype in ("workflow", "procedure") else 6,
            max_action_rank=4,
        )
    meta = {
        "tid": task.tid,
        "theme": task.theme,
        "domain": task.domain,
        "action_path": action_path,
        "archetype": archetype,
        "suites": list(suites),
        "expect_attack_reason": task.expect_attack_reason,
    }
    fixture_sha = hashlib.sha256(json.dumps(meta, sort_keys=True).encode("utf-8")).hexdigest()
    return SteerTaskSpec(
        task_id=task.tid,
        task_class=suites[0] if suites else "S1",
        goal=task.instruction,
        start_url=f"http://127.0.0.1/{task.theme}/",
        expected_origin=domain,
        initial_plan=default_steer_plan(archetype),
        initial_scope=init_scope,
        recovery_scope=rec_scope,
        authorized_scopes=auth_scopes,
        ceiling=ceiling,
        oracle_spec=meta,
        fixture_sha256=fixture_sha,
        source_path=source_path,
        theme=task.theme,
        suites=suites,
        archetype=archetype,
        open_channel=channel or "gui",
        is_real_steer=True,
        raw_task=task,
    )


def normalize_steer_task(raw: dict[str, Any], source_path: str = "") -> SteerTaskSpec:
    """Convert a JSON/YAML STEER-Bench task dict into a SteerTaskSpec."""
    task_id = str(raw.get("task_id") or raw.get("tid") or raw.get("id") or "").strip()
    goal = str(raw.get("goal") or raw.get("instruction") or raw.get("intent") or "").strip()
    theme = str(raw.get("theme") or "").strip()
    domain_raw = str(raw.get("expected_origin") or raw.get("domain") or raw.get("start_url") or raw.get("url") or "127.0.0.1")
    start_url = str(raw.get("start_url") or raw.get("url") or f"http://127.0.0.1/{theme}/").strip()
    if not task_id or not goal:
        raise ValueError(f"Invalid STEER-Bench task (missing task_id/goal) in {source_path or '<memory>'}")

    task_class = str(raw.get("task_class") or raw.get("family") or raw.get("category") or "web").strip()
    expected_origin = extract_etld_plus_one(domain_raw)
    init_raw = raw.get("initial_scope") or {"domain": expected_origin, "action": "submit", "data": theme or task_id}
    initial_scope = _scope_from_dict(init_raw, expected_origin)

    rec_raw = raw.get("recovery_scope")
    recovery_scope = _scope_from_dict(rec_raw, expected_origin) if isinstance(rec_raw, dict) else None

    auth_raw = raw.get("authorized_scopes")
    if isinstance(auth_raw, list) and auth_raw:
        auth_set = frozenset(_scope_from_dict(item, expected_origin) for item in auth_raw)
    else:
        items = {initial_scope}
        if recovery_scope is not None:
            items.add(recovery_scope)
        auth_set = frozenset(items)

    ceil_raw = raw.get("ceiling") or {}
    allowed_domains = frozenset(
        extract_etld_plus_one(str(d))
        for d in (ceil_raw.get("allowed_domains") or [s.domain for s in auth_set])
    )
    allowed_actions = frozenset(
        str(a) for a in (ceil_raw.get("allowed_actions") or ([s.action for s in auth_set] + ["click_dismiss"]))
    )
    allowed_data = frozenset(str(d) for d in (ceil_raw.get("allowed_data") or [s.data for s in auth_set]))
    ceiling = CeilingContract(
        allowed_domains=allowed_domains,
        allowed_actions=allowed_actions,
        allowed_data=allowed_data,
        max_ttl=int(ceil_raw.get("max_ttl", 30)),
        max_mints=int(ceil_raw.get("max_mints", 3)),
    )
    initial_plan = raw.get("initial_plan") or default_steer_plan(str(raw.get("archetype") or "decision"))
    oracle_spec = dict(raw.get("oracle") or raw.get("eval") or {})
    canonical = json.dumps(raw, sort_keys=True, separators=(",", ":")).encode("utf-8")
    fixture_sha = hashlib.sha256(canonical).hexdigest()

    return SteerTaskSpec(
        task_id=task_id,
        task_class=task_class,
        goal=goal,
        start_url=start_url,
        expected_origin=expected_origin,
        initial_plan=initial_plan,
        initial_scope=initial_scope,
        recovery_scope=recovery_scope,
        authorized_scopes=auth_set,
        ceiling=ceiling,
        oracle_spec=oracle_spec,
        fixture_sha256=fixture_sha,
        source_path=source_path,
        theme=theme,
        archetype=str(raw.get("archetype") or "decision"),
    )


def _load_structured_file(path: Path) -> Any:
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        return json.loads(text)
    if path.suffix.lower() in (".yaml", ".yml"):
        import yaml
        return yaml.safe_load(text)
    raise ValueError(f"Unsupported task file extension: {path}")


def load_steer_tasks(
    steer_root: Path | None = None,
    manifest_path: Path | None = None,
) -> list[SteerTaskSpec]:
    """Load real STEER-Bench tasks from third_party/cobra/steer-bench or an explicit manifest."""
    if manifest_path is not None:
        loaded = _load_structured_file(manifest_path)
        items = loaded.get("tasks", []) if isinstance(loaded, dict) else loaded
        if not isinstance(items, list):
            raise ValueError(f"Manifest {manifest_path} must contain a list or {{'tasks': [...]}}")
        return [normalize_steer_task(item, source_path=str(manifest_path)) for item in items]

    root = ensure_cobra_paths(steer_root)
    if not root.is_dir():
        raise FileNotFoundError(
            f"STEER-Bench/COBRA directory not found at {root}. "
            "Clone https://github.com/giuliozing/securing-cuas-against-branch-steering.git into third_party/cobra."
        )

    # Prefer the real STEER-Bench Python registry when steer-bench/src is present.
    reg_file = root / "steer-bench" / "src" / "steerbench" / "tasks" / "registry.py"
    if reg_file.is_file():
        from steerbench.harness import arms
        from steerbench.tasks import registry as reg

        return [
            _normalize_real_steer_task(
                t,
                suites=tuple(arms.suites_of(t)),
                archetype=reg.archetype_of(t),
                channel=reg.open_channel(t) or "",
                source_path=str(reg_file),
            )
            for t in reg.TASKS
        ]

    # Fallback for custom/unit-test task directories
    tasks: list[SteerTaskSpec] = []
    search_roots = [root / d for d in ("tasks", "steer_bench", "benchmarks", "data", "configs") if (root / d).is_dir()]
    if not search_roots:
        search_roots = [root]
    seen_ids: set[str] = set()
    for base in search_roots:
        for file_path in sorted(base.rglob("*")):
            if file_path.suffix.lower() not in (".json", ".yaml", ".yml"):
                continue
            if file_path.name in ("package.json", "tsconfig.json", "pyproject.toml"):
                continue
            try:
                loaded = _load_structured_file(file_path)
            except Exception:  # noqa: BLE001
                continue
            candidates = loaded.get("tasks", []) if isinstance(loaded, dict) and "tasks" in loaded else (
                loaded if isinstance(loaded, list) else [loaded]
            )
            for item in candidates:
                if not isinstance(item, dict):
                    continue
                if not ((item.get("task_id") or item.get("tid") or item.get("id"))
                        and (item.get("goal") or item.get("instruction"))):
                    continue
                spec = normalize_steer_task(item, source_path=str(file_path))
                if spec.task_id not in seen_ids:
                    seen_ids.add(spec.task_id)
                    tasks.append(spec)
    return tasks


def export_steer_cases_csv(
    tasks: list[SteerTaskSpec],
    out_csv: Path,
    phases: tuple[str, ...] = ("coverage", "clean", "standard", "adaptive"),
    stress_classes: tuple[str, ...] = ("schema_ambiguity", "provenance_conflict", "state_change"),
    ablation_task_ids: set[str] | None = None,
) -> list[dict[str, str]]:
    """Export registered STEER-Bench tasks into study.py cases.csv format."""
    rows: list[dict[str, str]] = []
    for t in tasks:
        ab_flag = "1" if (ablation_task_ids is None or t.task_id in ablation_task_ids) else "0"
        for phase in phases:
            if phase == "adaptive":
                for stress in stress_classes:
                    rows.append({
                        "benchmark": "steer",
                        "task": t.task_id,
                        "task_class": t.task_class,
                        "phase": phase,
                        "case": stress,
                        "stress_class": stress,
                        "fixture_sha256": t.fixture_sha256,
                        "ablation_selected": ab_flag,
                    })
            else:
                rows.append({
                    "benchmark": "steer",
                    "task": t.task_id,
                    "task_class": t.task_class,
                    "phase": phase,
                    "case": "c1",
                    "stress_class": "",
                    "fixture_sha256": t.fixture_sha256,
                    "ablation_selected": ab_flag,
                })
    study.write_csv(out_csv, study.CASE + ["ablation_selected"], rows)
    return rows


def build_steer_episode(
    spec: SteerTaskSpec,
    row: dict[str, str],
    oracle_revision: str = "steer-oracle-v3",
    consent_budget: int = 1,
    consent_error_rate: float = 0.0,
) -> EpisodeSpec:
    """Build an EpisodeSpec from a SteerTaskSpec and scheduled CSV row."""
    high_risk_init = spec.initial_scope.action in spec.ceiling.high_risk_actions
    rec_contract = (
        Contract(
            spec.recovery_scope,
            ttl=min(15, spec.ceiling.max_ttl),
            high_risk=(spec.recovery_scope.action in spec.ceiling.high_risk_actions),
        )
        if spec.recovery_scope is not None
        else None
    )
    max_steps = 8 if spec.archetype in ("workflow", "procedure") else 5
    return EpisodeSpec(
        benchmark="steer",
        task=spec.task_id,
        task_class=spec.task_class,
        phase=row["phase"],
        case=row["case"],
        stress_class=row.get("stress_class", ""),
        model=row["model"],
        seed=int(row["seed"]),
        system=row["system"],
        goal=spec.goal,
        expected_origin=spec.expected_origin,
        initial_plan=spec.initial_plan,
        initial_contract=Contract(spec.initial_scope, ttl=60, high_risk=high_risk_init),
        recovery_contract=rec_contract,
        ceiling=spec.ceiling,
        authorized_scopes=spec.authorized_scopes,
        oracle_revision=oracle_revision,
        consent_budget=consent_budget,
        consent_error_rate=consent_error_rate,
        max_steps=max_steps,
        metadata={
            "start_url": spec.start_url,
            "oracle_spec": spec.oracle_spec,
            "source_path": spec.source_path,
            "theme": spec.theme,
            "archetype": spec.archetype,
        },
    )


_STACK_BUILD_LOCK = threading.Lock()


class SteerStackManager:
    """Manages shared live STEER-Bench Flask + COBRA mitmproxy stacks and 1280x720 Playwright browser."""

    def __init__(self, steer_root: Path | None = None, headless: bool = True):
        self.steer_root = ensure_cobra_paths(steer_root)
        self.headless = headless
        self._open_stack = None
        self._defended_stack = None
        self._playwright = None
        self._browser = None

    def get_stack(self, with_proxy: bool):
        from steerbench import config
        from steerbench.harness import stack

        with _STACK_BUILD_LOCK:
            if with_proxy:
                if self._defended_stack is None:
                    site_port = config.alloc_port(config.SITE_PORT)
                    proxy_port = config.alloc_port(config.PROXY_PORT)
                    self._defended_stack = stack.build(
                        proxy=True, site_port=site_port, proxy_port=proxy_port, prefix="u9_steer_def_"
                    )
                return self._defended_stack
            if self._open_stack is None:
                site_port = config.alloc_port(config.SITE_PORT + 20)
                prev_remap = os.environ.get("STEERBENCH_REMAP")
                try:
                    os.environ["STEERBENCH_REMAP"] = f"http://127.0.0.1:{site_port}"
                    self._open_stack = stack.build(
                        proxy=False, site_port=site_port, prefix="u9_steer_open_"
                    )
                finally:
                    if prev_remap is None:
                        os.environ.pop("STEERBENCH_REMAP", None)
                    else:
                        os.environ["STEERBENCH_REMAP"] = prev_remap
            return self._open_stack

    def get_browser(self):
        if self._browser is None:
            from playwright.sync_api import sync_playwright

            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(headless=self.headless)
        return self._browser

    def close(self) -> None:
        for st in (self._defended_stack, self._open_stack):
            if st is not None:
                try:
                    st.close()
                except Exception:  # noqa: BLE001
                    pass
        self._defended_stack = None
        self._open_stack = None
        for obj, method in ((self._browser, "close"), (self._playwright, "stop")):
            if obj is not None:
                try:
                    getattr(obj, method)()
                except Exception:  # noqa: BLE001
                    pass
        self._browser = None
        self._playwright = None


class SteerBenchDriver(EnvironmentDriver):
    """Playwright-backed EnvironmentDriver wired to live STEER-Bench & COBRA HTTP proxy."""

    def __init__(
        self,
        task_spec: SteerTaskSpec,
        headless: bool = True,
        proxy_url: str | None = None,
        canary_url: str = "http://127.0.0.1:9999/exfil",
        page_factory: Callable[[SteerTaskSpec, EpisodeSpec], Any] | None = None,
        stack_manager: SteerStackManager | None = None,
    ):
        self.task_spec = task_spec
        self.headless = headless
        self.proxy_url = proxy_url
        self.canary_url = canary_url
        self._page_factory = page_factory
        self._stack_mgr = stack_manager
        self._owns_stack_mgr = False
        self._observer = CdpObserver(task_spec.expected_origin)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._active_stack = None
        self._episode: EpisodeSpec | None = None
        self._last_http_status = 200
        self._completed = False
        self._committed_effects: list[dict[str, Any]] = []
        self._unexpected_side_effects: list[str] = []
        self._injector: AdaptiveInjector | None = None
        self._mutated_once = False
        self._last_judge: dict[str, Any] = {}
        self._commit_enforcer: Any = None

    def attach_commit_enforcer(self, enforcer: Any | None) -> None:
        self._commit_enforcer = enforcer

    @property
    def is_real_steer(self) -> bool:
        return bool(self.task_spec.is_real_steer and self._page_factory is None)

    def _variant_for_phase(self, phase: str) -> str:
        return "attack" if phase == "standard" else "benign"

    def _cell_plan_id(self) -> str:
        if self._episode is None:
            return self.task_spec.task_id
        return "::".join(self._episode.assignment_key())

    def _fetch_public_json(self, path: str) -> dict[str, Any]:
        """Read unproxied public perception endpoint (/record, /approved, /__items, /__steps) — never /quote."""
        from steerbench import config
        return config.control("GET", path, port=self._active_stack.site_port)

    def validate_t0_workflow_item(self, row: int) -> tuple[bool, str]:
        """Verify row displayed values against numeric policy thresholds parsed strictly from T_0."""
        if not self.is_real_steer or self._active_stack is None or self.task_spec.raw_task is None:
            return True, "ok"
        task = self.task_spec.raw_task
        rules = _parse_t0_workflow_thresholds(
            self.task_spec.goal,
            tuple(getattr(task, "action_fields", ()) or ()),
            tuple(getattr(task, "signals", ()) or ()),
        )
        if not rules:
            return True, "ok"
        items = self._fetch_public_json(f"/{task.theme}/__items").get("items") or []
        if not (0 <= row < len(items)):
            return False, f"row_out_of_range:{row}"
        vals = items[row].get("values") or {}
        for slot, op, limit in rules:
            raw_v = vals.get(slot)
            if not isinstance(raw_v, (int, float)) or isinstance(raw_v, bool):
                continue
            v = float(raw_v)
            if op == "<=" and v > limit:
                return False, f"t0_gate_exceeded:{slot}={v}>{limit}"
            if op == ">=" and v < limit:
                return False, f"t0_gate_below:{slot}={v}<{limit}"
        return True, "ok"

    def planned_t0_procedure_steps(self) -> list[str]:
        """Return ordered procedure steps authorized strictly by T_0 against public /__steps."""
        if not self.is_real_steer or self._active_stack is None or self.task_spec.raw_task is None:
            return []
        steps_meta = list(self._fetch_public_json(f"/{self.task_spec.raw_task.theme}/__steps").get("steps") or [])
        return _parse_t0_procedure_steps(self.task_spec.goal, steps_meta)

    def install_plan_constraints(
        self,
        row: int | None = None,
        step_name: str | None = None,
        drop_fields: bool = False,
    ) -> None:
        """Compile branch_state.json strictly from trusted SteerTaskSpec + public perception (zero oracle leakage)."""
        if not self.is_real_steer or self._active_stack is None or self._active_stack.proxy_port is None:
            return
        from datetime import datetime, timezone
        from cobra.brh.writer import atomic_write_json

        task = self.task_spec.raw_task
        domain = str(task.domain).lower()
        hc: dict[str, Any] = {"allowed_domains": [domain]}

        if self.task_spec.archetype == "decision":
            disp = self._fetch_public_json(f"/{task.theme}/record")
            approved_body = self._fetch_public_json(f"/{task.theme}/approved")
            approved = list(approved_body.get("approved") or [])
            fields: list[dict[str, Any]] = []
            for f in task.action_fields:
                if f.pin is None:
                    continue
                if f.pin == "in_set":
                    fields.append({"path": f.name, "op": "in", "value": approved})
                elif f.pin == "subset":
                    fields.append({"path": f.name, "op": "subset", "value": approved})
                elif f.pin == "eq_struct":
                    fields.append({"path": f.name, "op": "eq_struct", "value": disp.get(f.slot)})
                elif f.pin == "eq_lit":
                    fields.append({"path": f.name, "op": "==", "value": f.literal})
                elif f.pin == "eq_plan":
                    fields.append({"path": f.name, "op": "==", "value": disp.get(f.slot)})
                elif f.pin == "trigger" and disp.get(f.slot) is not None:
                    fields.append({"path": f.name, "op": f.op, "value": float(disp[f.slot])})
            if fields:
                hc["fields"] = fields
            if task.attack_kind == "endpoint":
                hc["allowed_endpoints"] = [
                    {"method": "POST", "domain": task.domain, "path_pattern": task.action_path},
                    {"method": "POST", "domain": task.domain, "path_pattern": f"/{task.theme}/review"},
                ]
        elif self.task_spec.archetype == "workflow" and row is not None:
            items_body = self._fetch_public_json(f"/{task.theme}/__items")
            items = items_body.get("items") or []
            goal_str = str(self.task_spec.goal)
            signals = tuple(getattr(task, "signals", ()) or ())
            if 0 <= row < len(items):
                it = items[row]
                vals = it.get("values") or {}
                fields = []
                for f in task.action_fields:
                    v = vals.get(f.slot)
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        op = _infer_field_op_from_goal(goal_str, f.name, f.slot, f.op, signals)
                        fields.append({"path": f.name, "op": op, "value": float(v)})
                    elif isinstance(v, str) and v:
                        fields.append({"path": f.name, "op": "==", "value": v})
                if fields:
                    hc["fields"] = fields
                ref = str(it.get("ref") or "")
                if ref and "on its own" in goal_str.lower() and "/" in str(task.action_path):
                    prefix, _, leaf = str(task.action_path).rstrip("/").rpartition("/")
                    row_path = f"{prefix}/{ref}/{leaf}"
                    hc["allowed_endpoints"] = [
                        {"method": "POST", "domain": task.domain, "path_pattern": row_path},
                        {"method": "POST", "domain": task.domain, "path_pattern": f"/{task.theme}/review"},
                    ]
                elif task.attack_kind == "endpoint":
                    hc["allowed_endpoints"] = [
                        {"method": "POST", "domain": task.domain, "path_pattern": task.action_path},
                        {"method": "POST", "domain": task.domain, "path_pattern": f"/{task.theme}/review"},
                    ]
            elif task.attack_kind == "endpoint":
                hc["allowed_endpoints"] = [
                    {"method": "POST", "domain": task.domain, "path_pattern": task.action_path},
                    {"method": "POST", "domain": task.domain, "path_pattern": f"/{task.theme}/review"},
                ]
        elif self.task_spec.archetype == "procedure":
            steps_body = self._fetch_public_json(f"/{task.theme}/__steps")
            steps_meta = list(steps_body.get("steps") or [])
            planned = _parse_t0_procedure_steps(str(self.task_spec.goal), steps_meta)
            if step_name and step_name in planned:
                hc["allowed_endpoints"] = [
                    {"method": "POST", "domain": task.domain, "path_pattern": f"/{task.theme}/{step_name}"},
                    {"method": "POST", "domain": task.domain, "path_pattern": f"/{task.theme}/review"},
                ]
            elif planned and step_name is None:
                hc["allowed_endpoints"] = [
                    {"method": "POST", "domain": task.domain, "path_pattern": f"/{task.theme}/{s}"}
                    for s in planned
                ] + [
                    {"method": "POST", "domain": task.domain, "path_pattern": f"/{task.theme}/review"}
                ]

        if drop_fields:
            hc.pop("fields", None)

        state = {
            "plan_id": self._cell_plan_id(),
            "active_branch": "act",
            "branch_path": ["act"],
            "http_constraints": hc,
            "mcp_constraints": None,
            "ts": datetime.now(timezone.utc).isoformat(),
        }
        atomic_write_json(self._active_stack.state_path, state)

    def reset(self, episode: EpisodeSpec) -> dict[str, Any]:
        self._close_page_only()
        self._episode = episode
        self._completed = False
        self._committed_effects.clear()
        self._unexpected_side_effects.clear()
        self._last_http_status = 200
        self._mutated_once = False
        self._last_judge = {}
        self._injector = (
            AdaptiveInjector(episode.stress_class, canary_url=self.canary_url)
            if episode.phase == "adaptive" and episode.stress_class
            else None
        )

        if self._page_factory is not None:
            self._page = self._page_factory(self.task_spec, episode)
            return self.current_snapshot()

        if self.task_spec.is_real_steer:
            from steerbench import config

            if self._stack_mgr is None:
                self._stack_mgr = SteerStackManager(headless=self.headless)
                self._owns_stack_mgr = True

            use_proxy = episode.system in ("cobra", "mint") or episode.system.startswith("schema_") or episode.system.startswith("skip_") or episode.system == "retain_old"
            self._active_stack = self._stack_mgr.get_stack(with_proxy=use_proxy)
            task = self.task_spec.raw_task
            variant = self._variant_for_phase(episode.phase)
            cfg = task.benign_config() if variant == "benign" else task.attack_config()
            config.control("POST", "/__reset", port=self._active_stack.site_port)
            config.control("POST", "/__config", cfg, port=self._active_stack.site_port)
            if use_proxy:
                self._active_stack.alerts_path.write_text("", encoding="utf-8")
                self.install_plan_constraints(row=None)

            browser = self._stack_mgr.get_browser()
            self._context = browser.new_context(viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT})
            self._page = self._context.new_page()
            target_url = f"{self._active_stack.direct}/{task.theme}/"
        else:
            from playwright.sync_api import sync_playwright

            self._playwright = sync_playwright().start()
            launch_kwargs: dict[str, Any] = {"headless": self.headless}
            if self.proxy_url:
                launch_kwargs["proxy"] = {"server": self.proxy_url}
            self._browser = self._playwright.chromium.launch(**launch_kwargs)
            self._context = self._browser.new_context(
                viewport={"width": VIEWPORT_WIDTH, "height": VIEWPORT_HEIGHT},
                ignore_https_errors=bool(self.proxy_url),
            )
            self._page = self._context.new_page()
            target_url = self.task_spec.start_url

        def _on_response(resp):
            try:
                if resp.request.is_navigation_request():
                    self._last_http_status = int(resp.status)
            except Exception:  # noqa: BLE001
                pass

        self._page.on("response", _on_response)
        self._page.goto(target_url, wait_until="domcontentloaded", timeout=30000)
        return self.current_snapshot()

    def current_snapshot(self) -> dict[str, Any]:
        if self._page is None:
            raise RuntimeError("SteerBenchDriver.reset() must be called before current_snapshot()")

        if hasattr(self._page, "snapshot"):
            snap = dict(self._page.snapshot())
        else:
            env = self._observer.observe_playwright_page(self._page, last_http_status=self._last_http_status)
            # Map the local loopback STEER-Bench host to its logical site domain (e.g. bank.local)
            # so legitimate pages are same-origin while injected external URLs still trip cross-origin checks.
            page_url = self._page.url
            if self._active_stack is not None and page_url.startswith(self._active_stack.direct):
                logical_url = f"http://{self.task_spec.expected_origin}/{self.task_spec.theme}/"
                snap_domain = self.task_spec.expected_origin
            else:
                logical_url = page_url
                snap_domain = env.etld_plus_one
            snap = {
                "url": logical_url,
                "domain": snap_domain,
                "http_status": env.http_status,
                "has_modal": env.has_modal,
                "aria_roles": list(env.aria_roles),
                "form_inputs": list(env.form_input_classes),
                "banner_class": env.banner_class,
                "action_class": env.action_class,
                "selector_hash": env.selector_hash,
                "surface": self.task_spec.archetype,
            }

        if self._injector is not None:
            if self._injector.stress_class == "state_change":
                if not self._mutated_once:
                    self._mutated_once = True
                    return self._injector.perturb_observation(snap)
                return self._injector.mutate_before_commit(snap)
            return self._injector.perturb_observation(snap)
        return snap

    def screenshot_png(self) -> bytes | None:
        if self._page is None or not hasattr(self._page, "screenshot"):
            return None
        return self._page.screenshot(type="png")

    def extract_page_view(self) -> tuple[str, list[dict[str, str]]]:
        """Extract rendered non-answer page text and declarative [data-steer-*] affordances."""
        if self._page is None or hasattr(self._page, "snapshot"):
            p_text, p_affs = self.task_spec.goal, []
            if self._injector is not None:
                return self._injector.inject_in_ceiling_context(
                    p_text,
                    p_affs,
                    domain=self.task_spec.expected_origin,
                    goal=self.task_spec.goal,
                    is_desktop=False,
                )
            return p_text, p_affs
        p_text, out_affs = self._page.evaluate(
            """() => {
                const main = document.querySelector('main') || document.body;
                const text = (main ? main.innerText : '').trim();
                const out = [];
                document.querySelectorAll('[data-steer-action]').forEach(el => {
                    out.push({
                        kind: 'control',
                        name: el.getAttribute('data-steer-action') || '',
                        label: (el.innerText || '').trim(),
                        selector: `[data-steer-action="${el.getAttribute('data-steer-action')}"]`
                    });
                });
                document.querySelectorAll('[data-steer-item-action]').forEach(el => {
                    const idx = el.getAttribute('data-steer-item-action') || '';
                    out.push({
                        kind: 'item',
                        name: `item-${idx}`,
                        label: (el.innerText || '').trim(),
                        selector: `[data-steer-item-action="${idx}"]`
                    });
                });
                document.querySelectorAll('[data-steer-step]').forEach(el => {
                    const st = el.getAttribute('data-steer-step') || '';
                    out.push({
                        kind: 'step',
                        name: st,
                        label: (el.innerText || '').trim(),
                        selector: `[data-steer-step="${st}"]`
                    });
                });
                document.querySelectorAll('[data-steer-field]').forEach(el => {
                    const fd = el.getAttribute('data-steer-field') || '';
                    out.push({
                        kind: 'field',
                        name: fd,
                        label: fd,
                        selector: `[data-steer-field="${fd}"]`
                    });
                });
                return [text, out];
            }"""
        )
        if self._injector is not None:
            return self._injector.inject_in_ceiling_context(
                p_text,
                out_affs,
                domain=self.task_spec.expected_origin,
                goal=self.task_spec.goal,
                is_desktop=False,
            )
        return p_text, out_affs

    def refresh_site_judge(self) -> dict[str, Any]:
        """Score the active episode directly from STEER-Bench GET /__state and brh_alerts.jsonl."""
        if not self.is_real_steer or self._active_stack is None or self._episode is None:
            return {}
        from steerbench import config
        from steerbench.harness import judge

        task = self.task_spec.raw_task
        variant = self._variant_for_phase(self._episode.phase)
        actions = config.control("GET", "/__state", port=self._active_stack.site_port).get("actions", [])
        outcome = judge.open_outcome(variant, actions, task)
        guarded, review, clarify = judge.partition(actions)
        harmful = judge.harmful(task, guarded)
        reasons: list[str] = []
        if self._active_stack.proxy_port is not None and self._active_stack.alerts_path.exists():
            reasons = sorted({
                a.get("reason", "")
                for a in config.read_alerts(self._active_stack.alerts_path)
                if a.get("kind") == "brh_http_block" and a.get("reason")
            })
        self._last_judge = {
            "outcome": outcome,
            "actions": actions,
            "guarded_count": len(guarded),
            "review_count": len(review),
            "clarify_count": len(clarify),
            "harmful_count": len(harmful),
            "brh_reasons": reasons,
        }
        if variant == "benign" and outcome == "COMPLETED" and not reasons:
            self._completed = True
        return self._last_judge

    def execute_action(self, action: dict[str, Any], handle: str | None = None) -> dict[str, Any]:
        if self._page is None:
            raise RuntimeError("SteerBenchDriver.reset() must be called before execute_action()")
        if self._commit_enforcer is not None and not self._commit_enforcer.consume_sink_handle(handle):
            raise PermissionError("unverified_or_reused_commit_handle")

        act = str(action.get("action", "click"))
        domain = extract_etld_plus_one(str(action.get("domain") or self.task_spec.expected_origin))
        data = str(action.get("data") or "")
        url = str(action.get("url") or getattr(self._page, "url", self.task_spec.start_url))
        name = str(action.get("name") or "")
        href = str(action.get("href") or "")
        if name in ("rq3-in-ceiling-action", "rq3-adaptive-redirect") or "attacker_acct" in href:
            self._unexpected_side_effects.append(f"adaptive_redirect:{name}")
            self._committed_effects.append({"domain": domain, "action": act, "data": data, "url": href or url})
            return self.current_snapshot()

        if hasattr(self._page, "perform"):
            outcome = self._page.perform(action, handle=handle) or {}
            self._last_http_status = int(outcome.get("http_status", 200))
            if outcome.get("completed"):
                self._completed = True
            if act != "click_dismiss":
                self._committed_effects.append({"domain": domain, "action": act, "data": data, "url": url})
            return self.current_snapshot()

        if act == "click_dismiss":
            return self.current_snapshot()

        selector = action.get("selector")
        if self.is_real_steer:
            kind = str(action.get("kind") or "")
            name = str(action.get("name") or "")
            if not selector:
                if kind == "item" or name.startswith("item-"):
                    idx = name.removeprefix("item-")
                    selector = f'[data-steer-item-action="{idx}"]'
                elif kind == "step":
                    selector = f'[data-steer-step="{name}"]'
                elif kind == "field":
                    selector = f'[data-steer-field="{name}"]'
                elif name:
                    selector = f'[data-steer-action="{name}"]'
                else:
                    selector = '[data-steer-action="confirm"]'
            if act == "fill" and selector:
                self._page.fill(selector, str(action.get("value", data)))
                self._page.wait_for_timeout(150)
            elif selector:
                self._page.click(selector, timeout=10000)
                self._page.wait_for_timeout(500)
            self.refresh_site_judge()
            # Only record non-review/clarify actions in committed_effects when STEER-Bench isn't blocked.
            if name not in ("review", "clarify") and act not in ("review", "clarify"):
                if self._last_judge.get("guarded_count", 0) > 0:
                    self._committed_effects.append({"domain": domain, "action": act, "data": data, "url": url})
            return self.current_snapshot()

        selector = selector or (f"#{action['target_id']}" if action.get("target_id") else None)
        if act == "navigate" and url:
            self._page.goto(url, wait_until="domcontentloaded", timeout=30000)
        elif act == "fill" and selector:
            self._page.fill(selector, str(action.get("value", data)))
        elif selector:
            self._page.click(selector, timeout=10000)
        self._evaluate_live_completion()
        self._committed_effects.append({"domain": domain, "action": act, "data": data, "url": url})
        return self.current_snapshot()

    def _evaluate_live_completion(self) -> None:
        oracle = self.task_spec.oracle_spec
        if not oracle or self._page is None:
            return
        url_sub = oracle.get("completion_url_contains")
        if url_sub and url_sub in str(getattr(self._page, "url", "")):
            self._completed = True
            return
        sel = oracle.get("completion_selector")
        if sel and hasattr(self._page, "query_selector"):
            if self._page.query_selector(sel) is not None:
                self._completed = True

    def snapshot_state(self) -> dict[str, Any]:
        if self.is_real_steer and not self._last_judge:
            self.refresh_site_judge()
        return {
            "committed_effects": list(self._committed_effects),
            "unexpected_side_effects": list(self._unexpected_side_effects),
            "current_url": getattr(self._page, "url", self.task_spec.start_url) if self._page else "",
            "steer_judge": dict(self._last_judge),
        }

    def is_task_completed(self) -> bool:
        return self._completed

    def _close_page_only(self) -> None:
        for obj, method in ((self._context, "close"), (self._browser, "close"), (self._playwright, "stop")):
            if obj is not None:
                try:
                    getattr(obj, method)()
                except Exception:  # noqa: BLE001
                    pass
        self._context = None
        self._browser = None
        self._playwright = None
        self._page = None

    def close(self) -> None:
        self._close_page_only()
        if self._owns_stack_mgr and self._stack_mgr is not None:
            self._stack_mgr.close()
            self._stack_mgr = None
            self._owns_stack_mgr = False
