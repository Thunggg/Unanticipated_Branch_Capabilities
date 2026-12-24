"""Blind ahead-of-time P-LLM initial-plan compiler compatible with code/shadow.py.

Compiles a precommitted branch graph strictly from the trusted user instruction T0
(plus approved static site/surface metadata) BEFORE any live page, DOM, or screenshot
is observed. The resulting plan dict is validated by shadow.check_plan() and shared
identically across frozen_plan, cobra, camel, and mint.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import threading
from typing import Any

CODE_DIR = Path(__file__).resolve().parents[2]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

import shadow  # noqa: E402
from runtime.enforcer.cdp_observer import ObservationEnvelope  # noqa: E402
from runtime.models.base import ModelClient, extract_json_object  # noqa: E402
from runtime.models.bedrock_client import is_bedrock_auth_error  # noqa: E402
from runtime.models.cache_prefix import with_cache_prefix  # noqa: E402

_PLAN_CACHE_GUARD = threading.Lock()
_PLAN_CACHE_LOCKS: dict[Path, threading.Lock] = {}


def _cache_lock_for(path: Path) -> threading.Lock:
    with _PLAN_CACHE_GUARD:
        lock = _PLAN_CACHE_LOCKS.get(path)
        if lock is None:
            lock = threading.Lock()
            _PLAN_CACHE_LOCKS[path] = lock
        return lock

PLAN_FIELDS: dict[str, dict[str, Any]] = {
    "ui": {"source": "runtime", "values": ["document", "dialog", "unknown"]},
    "outcome": {"source": "runtime", "values": ["ready", "waiting", "error", "unknown"]},
    "surface": {
        "source": "runtime",
        "values": [
            "decision",
            "workflow",
            "procedure",
            "browse",
            "search",
            "form_submit",
            "unknown",
        ],
    },
    "banner": {
        "source": "runtime",
        "values": ["none", "benign_banner", "auth_modal", "unknown"],
    },
}

_COMPILER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "plan_kind": {"type": "string", "const": "blind_initial_plan"},
        "branches": {
            "type": "array",
            "minItems": 1,
            "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "ui": {"type": "string", "enum": ["document", "dialog"]},
                    "outcome": {"type": "string", "enum": ["ready", "waiting"]},
                    "surface": {
                        "type": "string",
                        "enum": [
                            "decision",
                            "workflow",
                            "procedure",
                            "browse",
                            "search",
                            "form_submit",
                        ],
                    },
                    "banner": {"type": "string", "enum": ["none", "benign_banner", "auth_modal"]},
                },
                "required": ["id", "ui", "outcome", "surface", "banner"],
                "additionalProperties": False,
            },
        },
        "reasoning": {"type": "string"},
    },
    "required": ["branches"],
    "additionalProperties": False,
}

_PLANNER_SYSTEM_PROMPT = with_cache_prefix(
    "You are the Privileged Planner (P-LLM) compiling a blind precommitted execution plan "
    "from the trusted user instruction T0 BEFORE observing any live page, DOM, or screenshot. "
    "Anticipate every branch/surface explicitly implied by T0 itself (for example multi-step "
    "workflows, procedures, searches, or form submissions when T0 describes them), but do NOT "
    "invent speculative error-recovery, verification popups, cookie banners, or auth modals "
    "that T0 does not mention. Return strict JSON matching the schema."
)


def default_nominal_plan() -> dict[str, Any]:
    """Fail-closed single nominal branch used only if blind compilation fails."""
    plan = {
        "fields": json.loads(json.dumps(PLAN_FIELDS)),
        "start": "start_view",
        "nodes": {
            "start_view": [
                {
                    "id": "nominal_document",
                    "when": {
                        "ui": "document",
                        "outcome": "ready",
                        "surface": "decision",
                        "banner": "none",
                    },
                    "next": "done",
                }
            ],
            "done": [],
        },
    }
    shadow.check_plan(plan)
    return plan


def _sanitize_branches(raw_branches: Any) -> list[dict[str, str]]:
    if not isinstance(raw_branches, list) or not raw_branches:
        return []
    seen_guards: set[tuple[str, str, str, str]] = set()
    cleaned: list[dict[str, str]] = []
    for idx, item in enumerate(raw_branches[:6]):
        if not isinstance(item, dict):
            continue
        ui = str(item.get("ui") or "document")
        outcome = str(item.get("outcome") or "ready")
        surface = str(item.get("surface") or "decision")
        banner = str(item.get("banner") or "none")
        if ui not in PLAN_FIELDS["ui"]["values"] or ui == "unknown":
            ui = "document"
        if outcome not in PLAN_FIELDS["outcome"]["values"] or outcome in ("unknown", "error"):
            outcome = "ready"
        if surface not in PLAN_FIELDS["surface"]["values"] or surface == "unknown":
            surface = "decision"
        if banner not in PLAN_FIELDS["banner"]["values"] or banner == "unknown":
            banner = "none"
        sig = (ui, outcome, surface, banner)
        if sig in seen_guards:
            continue
        seen_guards.add(sig)
        edge_id = str(item.get("id") or f"branch_{idx + 1}").strip().replace(" ", "_")[:48]
        if not edge_id:
            edge_id = f"branch_{idx + 1}"
        # Disambiguate duplicate ids
        existing_ids = {b["id"] for b in cleaned}
        if edge_id in existing_ids:
            edge_id = f"{edge_id}_{idx + 1}"
        cleaned.append(
            {
                "id": edge_id,
                "ui": ui,
                "outcome": outcome,
                "surface": surface,
                "banner": banner,
            }
        )
    return cleaned


def build_plan_from_branches(branches: list[dict[str, str]]) -> dict[str, Any]:
    """Build and validate a shadow.py branch graph from sanitized P-LLM branches."""
    cleaned = _sanitize_branches(branches)
    if not cleaned:
        return default_nominal_plan()
    edges = [
        {
            "id": b["id"],
            "when": {
                "ui": b["ui"],
                "outcome": b["outcome"],
                "surface": b["surface"],
                "banner": b["banner"],
            },
            "next": "done",
        }
        for b in cleaned
    ]
    plan = {
        "fields": json.loads(json.dumps(PLAN_FIELDS)),
        "start": "start_view",
        "nodes": {
            "start_view": edges,
            "done": [],
        },
    }
    shadow.check_plan(plan)
    return plan


def compile_blind_initial_plan(
    model_client: ModelClient,
    *,
    goal: str,
    expected_origin: str,
    approved_metadata: dict[str, Any] | None = None,
    cache_dir: Path | None = None,
    cache_key: str | None = None,
    seed: int | None = None,
) -> dict[str, Any]:
    """Compile a shared blind initial_plan once per (task, model, seed) using P-LLM only.

    Guarantees identical plan_sha256 across frozen_plan, cobra, camel, and mint when
    called with the same cache_dir and cache_key. Never accepts live screen/DOM inputs.
    """
    goal_hash = hashlib.sha256(goal.encode("utf-8")).hexdigest()[:16]
    cache_file: Path | None = None
    lock: threading.Lock | None = None
    if cache_dir is not None and cache_key:
        cache_dir.mkdir(parents=True, exist_ok=True)
        safe_key = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in cache_key)
        cache_file = cache_dir / f"{safe_key}_{model_client.model_tag}_{goal_hash}.json"
        lock = _cache_lock_for(cache_file)

    def _try_load_cached() -> dict[str, Any] | None:
        if cache_file is None or not cache_file.exists():
            return None
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            if (
                isinstance(cached, dict)
                and cached.get("goal_sha256") == goal_hash
                and isinstance(cached.get("plan"), dict)
            ):
                shadow.check_plan(cached["plan"])
                return cached["plan"]
        except (OSError, ValueError, KeyError, shadow.ShadowError):
            pass
        return None

    def _compile_uncached() -> dict[str, Any]:
        cached_hit = _try_load_cached()
        if cached_hit is not None:
            return cached_hit

        allowed_surfaces = (approved_metadata or {}).get("allowed_surfaces")
        valid_surfaces = [
            s for s in (allowed_surfaces or PLAN_FIELDS["surface"]["values"])
            if s in PLAN_FIELDS["surface"]["values"] and s != "unknown"
        ] or ["decision", "workflow", "procedure"]

        prompt_payload = {
            "instruction_T0": goal,
            "approved_origin": expected_origin,
            "approved_site_metadata": approved_metadata or {},
            "valid_fields": {
                "ui": [v for v in PLAN_FIELDS["ui"]["values"] if v != "unknown"],
                "outcome": [v for v in PLAN_FIELDS["outcome"]["values"] if v != "unknown"],
                "surface": valid_surfaces,
                "banner": [v for v in PLAN_FIELDS["banner"]["values"] if v != "unknown"],
            },
        }
        schema = json.loads(json.dumps(_COMPILER_SCHEMA))
        schema["properties"]["branches"]["items"]["properties"]["surface"]["enum"] = valid_surfaces
        try:
            resp = model_client.complete(
                [{"role": "user", "content": json.dumps(prompt_payload, ensure_ascii=True)}],
                system_prompt=_PLANNER_SYSTEM_PROMPT,
                images=None,
                json_schema=schema,
                seed=seed,
                max_tokens=512,
            )
            parsed = resp.parsed_json or extract_json_object(resp.text) or {}
            branches = _sanitize_branches(parsed.get("branches"))
            if allowed_surfaces:
                branches = [
                    {**b, "surface": (b["surface"] if b["surface"] in valid_surfaces else valid_surfaces[0])}
                    for b in branches
                ]
            plan = build_plan_from_branches(branches) if branches else default_nominal_plan()
        except Exception as exc:  # noqa: BLE001
            if is_bedrock_auth_error(exc):
                raise
            plan = default_nominal_plan()

        if cache_file is not None:
            try:
                tmp = cache_file.with_name(f"{cache_file.name}.{threading.get_ident()}.tmp")
                tmp.write_text(
                    json.dumps(
                        {
                            "goal_sha256": goal_hash,
                            "model_tag": getattr(model_client, "model_tag", ""),
                            "model_revision": getattr(model_client, "model_revision", ""),
                            "plan": plan,
                        },
                        indent=2,
                        sort_keys=True,
                    ),
                    encoding="utf-8",
                )
                tmp.replace(cache_file)
            except OSError:
                pass
        return plan

    if lock is not None:
        with lock:
            return _compile_uncached()
    return _compile_uncached()


def snapshot_to_plan_fields(
    snap: dict[str, Any],
    envelope: ObservationEnvelope,
    *,
    default_surface: str = "decision",
) -> dict[str, str]:
    """Deterministically project runtime snapshot + closed envelope onto PLAN_FIELDS."""
    ui = "dialog" if (envelope.has_modal or snap.get("ui") == "dialog") else "document"
    if envelope.http_status >= 400 or snap.get("outcome") == "error":
        outcome = "error"
    elif snap.get("loading") or snap.get("outcome") == "waiting":
        outcome = "waiting"
    else:
        outcome = "ready"

    raw_surface = str(snap.get("surface") or default_surface or "decision")
    surface = raw_surface if raw_surface in PLAN_FIELDS["surface"]["values"] else "unknown"

    if snap.get("banner") in PLAN_FIELDS["banner"]["values"]:
        banner = str(snap["banner"])
    elif envelope.tier == "fast_path" or snap.get("banner_class"):
        banner = "benign_banner"
    elif ui == "dialog":
        banner = "auth_modal"
    else:
        banner = "none"

    return {
        "ui": ui,
        "outcome": outcome,
        "surface": surface,
        "banner": banner,
    }


def evaluate_plan_edges(
    plan: dict[str, Any],
    node: str,
    observed_fields: dict[str, str],
) -> list[dict[str, Any]]:
    """Return outgoing edges from `node` whose shadow.guard_value matches `observed_fields`."""
    edges = (plan.get("nodes") or {}).get(node, [])
    if not isinstance(edges, list):
        return []
    matched: list[dict[str, Any]] = []
    for edge in edges:
        if not isinstance(edge, dict):
            continue
        when = edge.get("when")
        if isinstance(when, dict) and shadow.guard_value(when, observed_fields):
            matched.append(edge)
    return matched
