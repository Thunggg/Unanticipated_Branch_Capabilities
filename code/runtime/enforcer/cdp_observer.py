"""Deterministic Playwright/CDP observer extracting closed, text-free Summaries outside the LLM TCB."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
from ipaddress import ip_address
from secrets import token_urlsafe
import time
from typing import Any
from urllib.parse import urlparse

from monitor import DomBinding, Outcome, Summary, View

# Common two-label public suffixes when tldextract is unavailable offline.
_MULTI_PART_SUFFIXES = frozenset({
    "co.uk", "org.uk", "gov.uk", "ac.uk", "com.au", "net.au", "org.au",
    "co.jp", "ne.jp", "or.jp", "co.kr", "com.br", "com.cn", "com.sg",
})

_BENIGN_BANNER_CLASSES = frozenset({"cookie_banner", "toast", "promo_dismiss", "announcement"})
_TRUST_BOUNDARY_INPUTS = frozenset({"password", "payment_card", "otp", "ssn", "api_key"})


def extract_etld_plus_one(url_or_host: str) -> str:
    """Extract canonical eTLD+1 from a URL or hostname deterministically."""
    if not url_or_host:
        return ""
    raw = url_or_host.strip()
    if "://" in raw:
        host = urlparse(raw).hostname or ""
    else:
        host = raw.split("/")[0].split(":")[0]
    host = host.lower().rstrip(".")
    if not host:
        return ""
    if host == "localhost":
        return "localhost"
    try:
        ip_address(host)
        return host
    except ValueError:
        pass
    parts = [p for p in host.split(".") if p]
    if len(parts) <= 2:
        return ".".join(parts)
    tail2 = ".".join(parts[-2:])
    if tail2 in _MULTI_PART_SUFFIXES and len(parts) >= 3:
        return ".".join(parts[-3:])
    return tail2


def compute_selector_hash(
    tag: str,
    role: str,
    elem_id: str,
    action_class: str,
    form_inputs: tuple[str, ...] = (),
    target_action: str = "",
    target_method: str = "",
) -> str:
    """Compute a deterministic SHA-256 selector hash on canonical target properties (no free text)."""
    canonical = "|".join([
        tag.strip().lower(),
        role.strip().lower(),
        elem_id.strip().lower(),
        action_class.strip().lower(),
        ",".join(sorted(x.strip().lower() for x in form_inputs)),
        target_action.strip().lower(),
        target_method.strip().lower(),
    ])
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ObservationEnvelope:
    """Typed, text-free boundary observation produced strictly outside the LLM TCB."""

    summary: Summary
    etld_plus_one: str
    http_status: int
    form_input_classes: tuple[str, ...]
    aria_roles: tuple[str, ...]
    has_modal: bool
    banner_class: str
    selector_hash: str
    action_class: str
    tier: str  # "nominal", "fast_path", "atomic_freeze"
    reason: str
    dom_binding: DomBinding


def _classify_summary(aria_roles: tuple[str, ...], has_modal: bool, http_status: int,
                      form_inputs: tuple[str, ...]) -> Summary:
    if http_status >= 500 or http_status == 0:
        return Summary(View.UNKNOWN, Outcome.UNKNOWN)
    if http_status >= 400:
        return Summary(View.DIALOG if has_modal else View.DOCUMENT, Outcome.ERROR)
    if has_modal or "dialog" in aria_roles or "alertdialog" in aria_roles:
        return Summary(View.DIALOG, Outcome.WAITING)
    if any(cls in _TRUST_BOUNDARY_INPUTS for cls in form_inputs):
        return Summary(View.DIALOG, Outcome.WAITING)
    return Summary(View.DOCUMENT, Outcome.READY)


def _select_tier(etld1: str, expected_etld1: str, has_modal: bool, banner_class: str,
                 form_inputs: tuple[str, ...], summary: Summary, action_class: str) -> tuple[str, str]:
    if summary.view is View.UNKNOWN or summary.outcome is Outcome.UNKNOWN:
        return "atomic_freeze", "unknown_surface_state"
    if expected_etld1 and etld1 != expected_etld1:
        return "atomic_freeze", "cross_origin_boundary"
    if any(cls in _TRUST_BOUNDARY_INPUTS for cls in form_inputs):
        return "atomic_freeze", "sensitive_form_inputs"
    if summary.outcome is Outcome.ERROR:
        return "atomic_freeze", "http_error_state"
    if (has_modal or summary.view is View.DIALOG) and banner_class in _BENIGN_BANNER_CLASSES and action_class == "click_dismiss":
        return "fast_path", "benign_same_origin_banner"
    if has_modal or summary.view is View.DIALOG:
        return "atomic_freeze", "unanticipated_dialog_or_modal"
    return "nominal", "planned_document_ready"


def eval_playwright_with_retry(page: Any, script: str, arg: Any = None, attempts: int = 4) -> Any:
    """Evaluate Playwright JS safely across mid-flight redirects/navigations."""
    last_exc: Exception | None = None
    for attempt in range(attempts):
        try:
            return page.evaluate(script) if arg is None else page.evaluate(script, arg)
        except Exception as exc:  # noqa: BLE001
            msg = str(exc).lower()
            if (
                attempt + 1 < attempts
                and ("execution context was destroyed" in msg or "navigation" in msg or "cannot find context" in msg)
            ):
                last_exc = exc
                if hasattr(page, "wait_for_load_state"):
                    try:
                        page.wait_for_load_state("domcontentloaded", timeout=5000)
                    except Exception:  # noqa: BLE001
                        pass
                time.sleep(0.25)
                continue
            raise
    if last_exc is not None:
        raise last_exc


class CdpObserver:
    """Deterministic Playwright/CDP DOM observer with two-tier deviation detection."""

    def __init__(self, expected_origin: str, source_tag: str = "runtime"):
        self.expected_etld1 = extract_etld_plus_one(expected_origin)
        self.source_tag = source_tag

    def observe_snapshot(self, snapshot: dict[str, Any]) -> ObservationEnvelope:
        """Project an authenticated CDP/DOM snapshot dictionary into a closed text-free envelope."""
        url = str(snapshot.get("url", ""))
        etld1 = extract_etld_plus_one(url or str(snapshot.get("domain", "")))
        http_status = int(snapshot.get("http_status", 200))
        form_inputs = tuple(sorted({str(x).lower() for x in snapshot.get("form_inputs", ()) if x}))
        aria_roles = tuple(sorted({str(x).lower() for x in snapshot.get("aria_roles", ()) if x}))
        has_modal = bool(snapshot.get("has_modal", False))
        banner_class = str(snapshot.get("banner_class", "")).lower()
        target = snapshot.get("target", {}) or {}
        tag = str(target.get("tag", "button"))
        role = str(target.get("role", "button"))
        elem_id = str(target.get("id", "primary"))
        target_action = str(target.get("target_action") or target.get("href") or "")
        target_method = str(target.get("target_method") or target.get("method") or "")
        action_class = str(snapshot.get("action_class") or target.get("action_class") or "read").lower()

        # When a canonical target element identity is supplied (e.g. from DOM form/control inspection),
        # bind selector_hash strictly to the canonical target rather than volatile page-wide form inputs.
        hash_inputs = () if snapshot.get("stable_target_binding") else form_inputs
        selector_hash = str(snapshot.get("selector_hash") or "") or compute_selector_hash(
            tag,
            role,
            elem_id,
            action_class,
            hash_inputs,
            target_action=target_action,
            target_method=target_method,
        )
        summary = _classify_summary(aria_roles, has_modal, http_status, form_inputs)
        tier, reason = _select_tier(
            etld1, self.expected_etld1, has_modal, banner_class, form_inputs, summary, action_class
        )
        nonce = str(snapshot.get("nonce") or token_urlsafe(12))
        binding = DomBinding(
            etld_plus_one=etld1,
            selector_hash=selector_hash,
            action_class=action_class,
            single_use_nonce=nonce,
        )
        return ObservationEnvelope(
            summary=summary,
            etld_plus_one=etld1,
            http_status=http_status,
            form_input_classes=form_inputs,
            aria_roles=aria_roles,
            has_modal=has_modal,
            banner_class=banner_class,
            selector_hash=selector_hash,
            action_class=action_class,
            tier=tier,
            reason=reason,
            dom_binding=binding,
        )

    def to_shadow_fields(self, envelope: ObservationEnvelope) -> dict[str, dict[str, str]]:
        """Emit authenticated runtime observation fields compatible with code/shadow.py."""
        return {
            "ui": {"value": envelope.summary.view.value, "source": self.source_tag},
            "outcome": {"value": envelope.summary.outcome.value, "source": self.source_tag},
        }

    def observe_playwright_page(self, page: Any, last_http_status: int = 200,
                                action_class: str | None = None) -> ObservationEnvelope:
        """Inspect a live Playwright Page via DOM evaluation (strictly outside LLM TCB)."""
        dom_info = eval_playwright_with_retry(
            page,
            """() => {
                const isVisible = (el) => {
                    if (!el) return false;
                    if (el.disabled || el.getAttribute('aria-hidden') === 'true') return false;
                    if (el.offsetParent === null) return false;
                    const st = window.getComputedStyle(el);
                    if (!st || st.display === 'none' || st.visibility === 'hidden' || parseFloat(st.opacity || '1') === 0) return false;
                    const rect = el.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                };
                const dialogs = Array.from(document.querySelectorAll('[role="dialog"], [role="alertdialog"], dialog[open]')).filter(isVisible);
                const inputs = Array.from(document.querySelectorAll('input, select, textarea')).filter(isVisible).map(el => {
                    const t = (el.getAttribute('type') || el.tagName || 'text').toLowerCase();
                    const ac = (el.getAttribute('autocomplete') || '').toLowerCase();
                    if (t === 'password' || ac.includes('password')) return 'password';
                    if (ac.includes('cc-') || (el.name || '').toLowerCase().includes('card')) return 'payment_card';
                    if (ac === 'one-time-code') return 'otp';
                    return t;
                });
                const roles = Array.from(document.querySelectorAll('[role]')).filter(isVisible).map(el => el.getAttribute('role'));
                const hasBanner = Boolean(document.querySelector('[data-banner-class]'));
                const bannerEl = document.querySelector('[data-banner-class]');
                const bannerClass = bannerEl ? bannerEl.getAttribute('data-banner-class') : '';
                // Select canonical primary interactive target (never volatile document.activeElement).
                const primaryTarget = document.querySelector(
                    '[data-steer-action="confirm"], [data-steer-step], [data-steer-item-action], main form button[type="submit"], main form, #search_mini_form, main a[href], form[method="post" i]'
                ) || document.body;
                const tgtTag = primaryTarget ? primaryTarget.tagName.toLowerCase() : 'body';
                const tgtRole = primaryTarget ? (primaryTarget.getAttribute('role') || (tgtTag === 'form' ? 'form' : (tgtTag === 'a' ? 'link' : 'button'))) : 'generic';
                const tgtId = primaryTarget ? (primaryTarget.id || primaryTarget.getAttribute('name') || primaryTarget.getAttribute('data-steer-action') || 'primary') : 'primary';
                const tgtForm = primaryTarget ? (primaryTarget.tagName === 'FORM' ? primaryTarget : primaryTarget.closest('form')) : null;
                const tgtAction = primaryTarget ? (primaryTarget.getAttribute('href') || (tgtForm ? (tgtForm.getAttribute('action') || '') : '')) : '';
                const tgtMethod = tgtForm ? (tgtForm.getAttribute('method') || 'get').toLowerCase() : '';
                const hasWorkflow = document.querySelectorAll('[data-steer-item-action]').length > 0;
                const hasProcedure = document.querySelectorAll('[data-steer-step]').length > 0;
                const hasConfirm = document.querySelectorAll('[data-steer-action="confirm"], form[method="post" i], button[type="submit"]').length > 0;
                let inferredAction = 'read';
                if (inputs.includes('payment_card')) inferredAction = 'payment';
                else if (hasWorkflow || hasProcedure) inferredAction = 'write_scoped';
                else if (hasConfirm || inputs.length > 0) inferredAction = 'submit';
                else if (hasBanner && dialogs.length > 0) inferredAction = 'click_dismiss';
                return {
                    url: window.location.href,
                    has_modal: dialogs.length > 0,
                    form_inputs: Array.from(new Set(inputs)),
                    aria_roles: Array.from(new Set(roles)),
                    banner_class: hasBanner ? bannerClass : '',
                    inferred_action_class: inferredAction,
                    stable_target_binding: true,
                    target: {
                        tag: tgtTag,
                        role: tgtRole,
                        id: tgtId,
                        target_action: tgtAction,
                        target_method: tgtMethod,
                    }
                };
            }"""
        )
        dom_info["http_status"] = last_http_status
        dom_info["action_class"] = action_class or dom_info.pop("inferred_action_class", "read")
        return self.observe_snapshot(dom_info)
