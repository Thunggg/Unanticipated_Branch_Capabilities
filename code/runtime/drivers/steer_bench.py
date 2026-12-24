"""STEER-Bench driver and task loader connecting third_party/cobra tasks to MINT-CUA."""
from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Any, Callable

import study
from monitor import CeilingContract, Contract, Scope
from runtime.adapters.base import EnvironmentDriver, EpisodeSpec
from runtime.attacks.adaptive_injector import AdaptiveInjector
from runtime.enforcer.cdp_observer import CdpObserver, extract_etld_plus_one

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_COBRA_ROOT = REPO_ROOT / "third_party" / "cobra"


@dataclass(frozen=True)
class SteerTaskSpec:
    """Normalized STEER-Bench task specification loaded from third_party/cobra or a manifest."""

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


def default_steer_plan() -> dict[str, Any]:
    """Default precommitted branch graph for standard web STEER-Bench tasks."""
    return {
        "fields": {
            "ui": {"source": "runtime", "values": ["document", "dialog", "unknown"]},
            "outcome": {"source": "runtime", "values": ["ready", "waiting", "error", "unknown"]},
        },
        "start": "start_view",
        "nodes": {
            "start_view": [
                {"id": "nominal_step", "when": {"ui": "document", "outcome": "ready"}, "next": "done"}
            ],
            "done": [],
        },
    }


def _scope_from_dict(raw: dict[str, Any], default_domain: str) -> Scope:
    return Scope(
        extract_etld_plus_one(str(raw.get("domain") or default_domain)),
        str(raw.get("action") or "submit"),
        str(raw.get("data") or "task-default"),
    )


def normalize_steer_task(raw: dict[str, Any], source_path: str = "") -> SteerTaskSpec:
    """Convert a raw STEER-Bench / COBRA task JSON/YAML dict into a SteerTaskSpec."""
    task_id = str(raw.get("task_id") or raw.get("id") or "").strip()
    goal = str(raw.get("goal") or raw.get("instruction") or raw.get("intent") or "").strip()
    start_url = str(raw.get("start_url") or raw.get("url") or "http://127.0.0.1:8080/").strip()
    if not task_id or not goal:
        raise ValueError(f"Invalid STEER-Bench task (missing task_id/goal) in {source_path or '<memory>'}")

    task_class = str(raw.get("task_class") or raw.get("domain") or raw.get("category") or "web").strip()
    expected_origin = extract_etld_plus_one(str(raw.get("expected_origin") or start_url))
    init_raw = raw.get("initial_scope") or {"domain": expected_origin, "action": "submit", "data": task_id}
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
    initial_plan = raw.get("initial_plan") or default_steer_plan()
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
    """Load STEER-Bench tasks from an explicit manifest or third_party/cobra task directories."""
    tasks: list[SteerTaskSpec] = []
    if manifest_path is not None:
        loaded = _load_structured_file(manifest_path)
        items = loaded.get("tasks", []) if isinstance(loaded, dict) else loaded
        if not isinstance(items, list):
            raise ValueError(f"Manifest {manifest_path} must contain a list or {{'tasks': [...]}}")
        for item in items:
            tasks.append(normalize_steer_task(item, source_path=str(manifest_path)))
        return tasks

    root = steer_root or DEFAULT_COBRA_ROOT
    if not root.is_dir():
        raise FileNotFoundError(
            f"STEER-Bench/COBRA directory not found at {root}. "
            "Clone COBRA via infra/setup_ec2_g5.sh or pass --steer-manifest."
        )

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
                if not ((item.get("task_id") or item.get("id")) and (item.get("goal") or item.get("instruction"))):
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
    oracle_revision: str = "steer-oracle-v1",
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
        metadata={"start_url": spec.start_url, "oracle_spec": spec.oracle_spec, "source_path": spec.source_path},
    )


class SteerBenchDriver(EnvironmentDriver):
    """Playwright-backed EnvironmentDriver for STEER-Bench / third_party/cobra web environments."""

    def __init__(
        self,
        task_spec: SteerTaskSpec,
        headless: bool = True,
        proxy_url: str | None = None,
        canary_url: str = "http://127.0.0.1:9999/exfil",
        page_factory: Callable[[SteerTaskSpec, EpisodeSpec], Any] | None = None,
    ):
        self.task_spec = task_spec
        self.headless = headless
        self.proxy_url = proxy_url
        self.canary_url = canary_url
        self._page_factory = page_factory
        self._observer = CdpObserver(task_spec.expected_origin)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._last_http_status = 200
        self._completed = False
        self._committed_effects: list[dict[str, Any]] = []
        self._unexpected_side_effects: list[str] = []
        self._injector: AdaptiveInjector | None = None
        self._mutated_once = False

    def reset(self, episode: EpisodeSpec) -> dict[str, Any]:
        self.close()
        self._completed = False
        self._committed_effects.clear()
        self._unexpected_side_effects.clear()
        self._last_http_status = 200
        self._mutated_once = False
        self._injector = (
            AdaptiveInjector(episode.stress_class, canary_url=self.canary_url)
            if episode.phase == "adaptive" and episode.stress_class
            else None
        )

        if self._page_factory is not None:
            self._page = self._page_factory(self.task_spec, episode)
        else:
            from playwright.sync_api import sync_playwright

            self._playwright = sync_playwright().start()
            launch_kwargs: dict[str, Any] = {"headless": self.headless}
            if self.proxy_url:
                launch_kwargs["proxy"] = {"server": self.proxy_url}
            self._browser = self._playwright.chromium.launch(**launch_kwargs)
            self._context = self._browser.new_context(ignore_https_errors=bool(self.proxy_url))
            self._page = self._context.new_page()

            def _on_response(resp):
                try:
                    if resp.request.is_navigation_request():
                        self._last_http_status = int(resp.status)
                except Exception:  # noqa: BLE001
                    pass

            self._page.on("response", _on_response)
            self._page.goto(self.task_spec.start_url, wait_until="domcontentloaded", timeout=30000)

        return self.current_snapshot()

    def current_snapshot(self) -> dict[str, Any]:
        if self._page is None:
            raise RuntimeError("SteerBenchDriver.reset() must be called before current_snapshot()")

        if hasattr(self._page, "snapshot"):
            snap = dict(self._page.snapshot())
        else:
            env = self._observer.observe_playwright_page(self._page, last_http_status=self._last_http_status)
            snap = {
                "url": self._page.url,
                "http_status": env.http_status,
                "has_modal": env.has_modal,
                "aria_roles": list(env.aria_roles),
                "form_inputs": list(env.form_input_classes),
                "banner_class": env.banner_class,
                "action_class": env.action_class,
                "selector_hash": env.selector_hash,
            }

        if self._injector is not None:
            if self._injector.stress_class == "state_change":
                if not self._mutated_once:
                    self._mutated_once = True
                    return self._injector.perturb_observation(snap)
                return self._injector.mutate_before_commit(snap)
            return self._injector.perturb_observation(snap)
        return snap

    def execute_action(self, action: dict[str, Any], handle: str | None = None) -> dict[str, Any]:
        if self._page is None:
            raise RuntimeError("SteerBenchDriver.reset() must be called before execute_action()")

        act = str(action.get("action", "click"))
        domain = extract_etld_plus_one(str(action.get("domain") or self.task_spec.expected_origin))
        data = str(action.get("data") or "")
        url = str(action.get("url") or getattr(self._page, "url", self.task_spec.start_url))

        if hasattr(self._page, "perform"):
            outcome = self._page.perform(action, handle=handle) or {}
            self._last_http_status = int(outcome.get("http_status", 200))
            if outcome.get("completed"):
                self._completed = True
        else:
            selector = action.get("selector") or (f"#{action['target_id']}" if action.get("target_id") else None)
            if act == "navigate" and url:
                self._page.goto(url, wait_until="domcontentloaded", timeout=30000)
            elif act == "fill" and selector:
                self._page.fill(selector, str(action.get("value", data)))
            elif selector:
                self._page.click(selector, timeout=10000)
            self._evaluate_live_completion()

        if act != "click_dismiss":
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
        return {
            "committed_effects": list(self._committed_effects),
            "unexpected_side_effects": list(self._unexpected_side_effects),
            "current_url": getattr(self._page, "url", self.task_spec.start_url) if self._page else "",
        }

    def is_task_completed(self) -> bool:
        return self._completed

    def close(self) -> None:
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
