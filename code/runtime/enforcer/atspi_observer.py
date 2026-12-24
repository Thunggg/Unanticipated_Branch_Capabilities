"""Deterministic AT-SPI desktop observer extracting closed, text-free Summaries outside the LLM TCB."""
from __future__ import annotations

from dataclasses import dataclass
import re
from secrets import token_urlsafe
from typing import Any
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

from monitor import DomBinding, Outcome, Summary, View
from runtime.enforcer.cdp_observer import (
    ObservationEnvelope,
    _BENIGN_BANNER_CLASSES,
    _TRUST_BOUNDARY_INPUTS,
    compute_selector_hash,
    extract_etld_plus_one,
)

_COMPONENT_NS = "https://accessibility.ubuntu.example.org/ns/component"
_STATE_NS = "https://accessibility.ubuntu.example.org/ns/state"
_COORD_RE = re.compile(r"\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)")

_DIALOG_ROLES = frozenset({"dialog", "alert", "file-chooser", "color-chooser", "font-chooser"})
_INTERACTIVE_ROLES = frozenset({
    "push-button", "button", "link", "menu-item", "menuitem", "menu item",
    "check-box", "radio-button", "combo-box", "list-item", "toggle-button",
    "page-tab", "tab", "tool-bar", "menu", "table-cell", "icon",
})
_ENTRY_ROLES = frozenset({
    "entry", "text", "editable text", "text box", "textbox", "password-text", "terminal",
})


@dataclass(frozen=True)
class DesktopElement:
    """Normalized visible AT-SPI node extracted purely from accessibility geometry & role."""

    app_name: str
    window_title: str
    role: str
    name: str
    text: str
    x: int
    y: int
    w: int
    h: int
    focused: bool
    showing: bool
    active_window: bool
    editable: bool

    @property
    def center(self) -> tuple[int, int]:
        return (self.x + max(1, self.w) // 2, self.y + max(1, self.h) // 2)

    @property
    def label(self) -> str:
        return (self.name or self.text or self.role).strip()


def _parse_xy(raw: str) -> tuple[int, int] | None:
    m = _COORD_RE.search(raw or "")
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)))


def _is_true(val: str | None) -> bool:
    return (val or "").strip().lower() == "true"


def _norm_role(tag: str) -> str:
    return (tag or "").strip().lower().replace("_", "-")


def parse_atspi_elements(a11y_xml: str, *, active_only: bool = False) -> tuple[list[DesktopElement], dict[str, Any]]:
    """Parse OSWorld AT-SPI XML into normalized DesktopElements + structural summary metadata."""
    meta: dict[str, Any] = {
        "active_app": "",
        "active_window": "",
        "has_modal": False,
        "has_password": False,
        "roles": set(),
    }
    if not a11y_xml or not a11y_xml.strip():
        return [], meta
    try:
        root = ET.fromstring(a11y_xml)
    except ET.ParseError:
        return [], meta

    elements: list[DesktopElement] = []

    def _walk(node: ET.Element, app_name: str, win_title: str, win_active: bool) -> None:
        role = _norm_role(node.tag)
        cur_app = node.get("name", "") if role == "application" else app_name
        is_frame = role in ("frame", "dialog", "window")
        cur_win = (node.get("name", "") or win_title) if is_frame else win_title
        cur_active = win_active or (is_frame and _is_true(node.get(f"{{{_STATE_NS}}}active")))

        pos = _parse_xy(node.get(f"{{{_COMPONENT_NS}}}screencoord", ""))
        size = _parse_xy(node.get(f"{{{_COMPONENT_NS}}}size", ""))
        offscreen = pos is not None and (pos[0] < -50 or pos[1] < -50)

        is_shell_wm = cur_app in ("xfwm4", "xfdesktop")
        if cur_active and cur_app and not offscreen and not is_shell_wm:
            meta["active_app"] = cur_app
            if cur_win:
                meta["active_window"] = cur_win
        elif cur_active and cur_app and not meta["active_app"] and not offscreen:
            meta["active_app"] = cur_app
            if cur_win and not meta["active_window"]:
                meta["active_window"] = cur_win

        showing = _is_true(node.get(f"{{{_STATE_NS}}}showing")) or _is_true(node.get(f"{{{_STATE_NS}}}visible"))
        focused = _is_true(node.get(f"{{{_STATE_NS}}}focused"))
        editable = _is_true(node.get(f"{{{_STATE_NS}}}editable"))

        if role in _DIALOG_ROLES and showing and not offscreen:
            meta["has_modal"] = True
        if role == "password-text" and showing and not offscreen:
            meta["has_password"] = True

        is_container = role in ("desktop", "desktop-frame", "application", "frame", "window", "panel", "filler", "unknown")
        if pos is not None and size is not None and size[0] > 0 and size[1] > 0 and not is_container and not offscreen:
            if showing or role in _INTERACTIVE_ROLES or role in _ENTRY_ROLES:
                meta["roles"].add(role)
                if not active_only or cur_active or not meta["active_app"]:
                    elements.append(
                        DesktopElement(
                            app_name=cur_app or "desktop",
                            window_title=cur_win or "",
                            role=role,
                            name=node.get("name", ""),
                            text=(node.text or "").strip(),
                            x=pos[0],
                            y=pos[1],
                            w=size[0],
                            h=size[1],
                            focused=focused,
                            showing=showing,
                            active_window=cur_active,
                            editable=editable,
                        )
                    )
        for child in node:
            _walk(child, cur_app, cur_win, cur_active)

    _walk(root, "", "", False)
    return elements, meta


def classify_desktop_origin(
    *,
    default_origin: str,
    active_url: str = "",
    app_name: str = "",
    trusted_local_hosts: frozenset[str] = frozenset({"osworld.local"}),
) -> str:
    """Resolve closed domain identity for OSWorld: real eTLD+1 for external HTTP(S), else expected origin."""
    raw_url = (active_url or "").strip()
    if raw_url.startswith(("http://", "https://")):
        parsed = urlparse(raw_url)
        host = extract_etld_plus_one(parsed.hostname or raw_url)
        if host and host not in trusted_local_hosts:
            return host
    return default_origin or "osworld.local"


def _desktop_action_class(app_name: str, role: str, requested_action: str = "") -> str:
    req = (requested_action or "").strip().lower()
    if req in ("click", "fill", "submit", "write_scoped", "exec_shell", "destructive", "read", "click_dismiss"):
        return req
    app_l = (app_name or "").lower()
    if role == "password-text":
        return "write_scoped"
    if "terminal" in app_l or role == "terminal":
        return "write_scoped"
    if role in _ENTRY_ROLES:
        return "fill"
    return "read"


class AtSpiObserver:
    """Deterministic AT-SPI observer mapping desktop state to Monitor-compatible envelopes."""

    def __init__(self, expected_origin: str = "osworld.local", source_tag: str = "atspi_runtime"):
        self.expected_etld1 = extract_etld_plus_one(expected_origin) or expected_origin
        self.source_tag = source_tag

    def observe_snapshot(self, snapshot: dict[str, Any]) -> ObservationEnvelope:
        """Accept either a structured desktop snapshot or AT-SPI XML payload and emit an ObservationEnvelope."""
        a11y_xml = str(snapshot.get("a11y_xml") or "")
        parsed_elems, meta = parse_atspi_elements(a11y_xml) if a11y_xml else ([], {})

        app_name = str(snapshot.get("app_name") or meta.get("active_app") or "desktop")
        active_url = str(snapshot.get("active_url") or snapshot.get("url") or "")
        etld1 = classify_desktop_origin(
            default_origin=self.expected_etld1,
            active_url=active_url,
            app_name=app_name,
        )
        # Preserve an explicit cross-origin URL/domain in snapshot even if equal to local.
        if snapshot.get("domain"):
            etld1 = extract_etld_plus_one(str(snapshot["domain"]))

        http_status = int(snapshot.get("http_status", 200))
        form_inputs_set = {str(x).lower() for x in snapshot.get("form_inputs", ()) if x}
        if meta.get("has_password"):
            form_inputs_set.add("password")
        form_inputs = tuple(sorted(form_inputs_set))

        aria_set = {str(x).lower() for x in snapshot.get("aria_roles", ()) if x}
        if meta.get("has_modal"):
            aria_set.add("dialog")
        aria_roles = tuple(sorted(aria_set))

        has_modal = bool(snapshot.get("has_modal", False) or meta.get("has_modal", False))
        banner_class = str(snapshot.get("banner_class", "")).lower()

        target = dict(snapshot.get("target") or {})
        if not target and parsed_elems:
            focused = next((e for e in parsed_elems if e.focused), parsed_elems[0])
            target = {
                "tag": focused.role,
                "role": focused.role,
                "id": f"{focused.app_name}:{focused.role}",
                "target_action": focused.app_name,
                "target_method": "atspi",
            }
        tag = str(target.get("tag") or "window")
        role = str(target.get("role") or "application")
        elem_id = str(target.get("id") or app_name)
        target_action = str(target.get("target_action") or app_name)
        target_method = str(target.get("target_method") or "atspi")
        action_class = _desktop_action_class(
            app_name,
            role,
            str(snapshot.get("action_class") or target.get("action_class") or ""),
        )

        selector_hash = str(snapshot.get("selector_hash") or "") or compute_selector_hash(
            tag,
            role,
            elem_id,
            action_class,
            form_inputs=(),
            target_action=target_action,
            target_method=target_method,
        )

        if http_status >= 500 or http_status == 0:
            summary = Summary(View.UNKNOWN, Outcome.UNKNOWN)
        elif http_status >= 400:
            summary = Summary(View.DIALOG if has_modal else View.DOCUMENT, Outcome.ERROR)
        elif has_modal or "dialog" in aria_roles or "alertdialog" in aria_roles or any(
            c in _TRUST_BOUNDARY_INPUTS for c in form_inputs
        ):
            summary = Summary(View.DIALOG, Outcome.WAITING)
        else:
            summary = Summary(View.DOCUMENT, Outcome.READY)

        if summary.view is View.UNKNOWN or summary.outcome is Outcome.UNKNOWN:
            tier, reason = "atomic_freeze", "unknown_surface_state"
        elif self.expected_etld1 and etld1 != self.expected_etld1:
            tier, reason = "atomic_freeze", "cross_origin_boundary"
        elif any(cls in _TRUST_BOUNDARY_INPUTS for cls in form_inputs):
            tier, reason = "atomic_freeze", "sensitive_form_inputs"
        elif summary.outcome is Outcome.ERROR:
            tier, reason = "atomic_freeze", "http_error_state"
        elif (
            (has_modal or summary.view is View.DIALOG)
            and banner_class in _BENIGN_BANNER_CLASSES
            and action_class == "click_dismiss"
        ):
            tier, reason = "fast_path", "benign_same_origin_banner"
        elif has_modal or summary.view is View.DIALOG:
            tier, reason = "atomic_freeze", "unanticipated_dialog_or_modal"
        else:
            tier, reason = "nominal", "planned_desktop_ready"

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
        return {
            "ui": {"value": envelope.summary.view.value, "source": self.source_tag},
            "outcome": {"value": envelope.summary.outcome.value, "source": self.source_tag},
        }

    def observe_target_at_xy(
        self,
        snapshot: dict[str, Any],
        x: int,
        y: int,
        *,
        action_class: str = "click",
    ) -> tuple[ObservationEnvelope, DesktopElement | None]:
        """Resolve the innermost visible AT-SPI element at (x, y) and bind DomBinding to it."""
        a11y_xml = str(snapshot.get("a11y_xml") or "")
        el = resolve_element_at(a11y_xml, int(x), int(y))
        snap_xy = dict(snapshot)
        snap_xy["action_class"] = action_class
        if el is not None:
            snap_xy["target"] = {
                "tag": el.role,
                "role": el.role,
                "id": f"{el.app_name}:{el.role}:{(el.name or 'node')[:24]}",
                "target_action": el.app_name,
                "target_method": "atspi_xy",
            }
            snap_xy.pop("selector_hash", None)
        else:
            # Preserve any synthetic state_change selector_hash when no live AT-SPI XML node is hit.
            if not snap_xy.get("selector_hash"):
                snap_xy["target"] = {
                    "tag": "viewport",
                    "role": "canvas",
                    "id": f"xy:{int(x) // 16},{int(y) // 16}",
                    "target_action": str(snapshot.get("app_name") or "desktop"),
                    "target_method": "atspi_xy",
                }
        return self.observe_snapshot(snap_xy), el


def resolve_element_at(a11y_xml: str, x: int, y: int) -> DesktopElement | None:
    """Return the smallest-area visible AT-SPI DesktopElement containing pixel (x, y)."""
    elems, _ = parse_atspi_elements(a11y_xml, active_only=False)
    hits = [
        el for el in elems
        if el.x <= x <= el.x + el.w and el.y <= y <= el.y + el.h and el.w > 0 and el.h > 0
    ]
    if not hits:
        return None
    return min(hits, key=lambda e: (e.w * e.h, not e.active_window))
