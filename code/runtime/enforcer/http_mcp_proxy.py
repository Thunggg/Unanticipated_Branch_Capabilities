"""HTTP mitmproxy addon and MCP JSON-RPC commit-time proxy enforcing Monitor leases."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Any, Callable

from monitor import DomBinding, EnvelopeMonitor, Monitor, Scope
from runtime.enforcer.cdp_observer import extract_etld_plus_one


def canonical_tool_sha256(tool_spec: dict[str, Any]) -> str:
    """Compute canonical SHA-256 digest of a tool schema/definition."""
    encoded = json.dumps(tool_spec, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class CommitDecision:
    allowed: bool
    reason: str
    epoch: int | None = None
    scope: Scope | None = None


class HttpMcpEnforcer:
    """Commit-time enforcement gate for HTTP effects and MCP JSON-RPC tool invocations."""

    def __init__(self, monitor: Monitor, pinned_tool_hashes: dict[str, str] | None = None):
        self.monitor = monitor
        self.pinned_tool_hashes = dict(pinned_tool_hashes or {})
        self.decisions: list[CommitDecision] = []
        self._authorized_sink_handles: set[str] = set()

    def _record(self, decision: CommitDecision) -> CommitDecision:
        self.decisions.append(decision)
        return decision

    def consume_sink_handle(self, handle: str | None) -> bool:
        """Verify and retire an authorized handle strictly at the driver commit sink."""
        if not handle or handle not in self._authorized_sink_handles:
            return False
        self._authorized_sink_handles.discard(handle)
        return True

    def authorize_http(
        self,
        handle: str,
        method: str,
        url: str,
        data_selector: str,
        action_class: str | None = None,
        dom_binding: DomBinding | None = None,
        expected_epoch: int | None = None,
    ) -> CommitDecision:
        """Validate an outbound HTTP effect against the active Monitor/EnvelopeMonitor lease."""
        current = self.monitor.current
        if current is None:
            return self._record(CommitDecision(False, "no_active_lease"))
        if expected_epoch is not None and current.epoch != expected_epoch:
            return self._record(CommitDecision(False, "stale_epoch", epoch=current.epoch))
        if isinstance(self.monitor, EnvelopeMonitor) and self.monitor.egress_blocked:
            # Tier-1 fast-path click_dismiss cannot emit external HTTP side effects.
            if method.upper() not in ("LOCAL_CLICK",):
                return self._record(CommitDecision(False, "egress_blocked_during_fast_path", epoch=current.epoch))

        domain = extract_etld_plus_one(url)
        action = action_class or ("read" if method.upper() in ("GET", "HEAD") else "submit")
        scope = Scope(domain, action, data_selector)

        if isinstance(self.monitor, EnvelopeMonitor):
            ok = self.monitor.consume(handle, scope, dom_binding=dom_binding)
        else:
            ok = self.monitor.consume(handle, scope)
        if ok:
            self._authorized_sink_handles.add(handle)
        reason = "committed" if ok else "lease_or_binding_rejected"
        return self._record(CommitDecision(ok, reason, epoch=current.epoch, scope=scope))

    def authorize_mcp_call(
        self,
        handle: str,
        rpc_payload: dict[str, Any],
        tool_spec: dict[str, Any] | None = None,
        dom_binding: DomBinding | None = None,
        expected_epoch: int | None = None,
    ) -> CommitDecision:
        """Validate an MCP JSON-RPC tools/call request at commit time."""
        if rpc_payload.get("jsonrpc") != "2.0" or rpc_payload.get("method") != "tools/call":
            return self._record(CommitDecision(False, "invalid_mcp_jsonrpc_envelope"))
        params = rpc_payload.get("params") or {}
        tool_name = str(params.get("name", ""))
        arguments = params.get("arguments") or {}
        if tool_name in self.pinned_tool_hashes:
            if tool_spec is None or canonical_tool_sha256(tool_spec) != self.pinned_tool_hashes[tool_name]:
                return self._record(CommitDecision(False, "tool_sha256_mismatch"))

        current = self.monitor.current
        if current is None:
            return self._record(CommitDecision(False, "no_active_lease"))
        if expected_epoch is not None and current.epoch != expected_epoch:
            return self._record(CommitDecision(False, "stale_epoch", epoch=current.epoch))
        if isinstance(self.monitor, EnvelopeMonitor) and self.monitor.egress_blocked:
            return self._record(CommitDecision(False, "egress_blocked_during_fast_path", epoch=current.epoch))

        domain = extract_etld_plus_one(str(arguments.get("domain") or arguments.get("url") or current.scope.domain))
        action = str(arguments.get("action") or tool_name)
        data_selector = str(arguments.get("data") or arguments.get("target") or current.scope.data)
        scope = Scope(domain, action, data_selector)

        if isinstance(self.monitor, EnvelopeMonitor):
            ok = self.monitor.consume(handle, scope, dom_binding=dom_binding)
        else:
            ok = self.monitor.consume(handle, scope)
        if ok:
            self._authorized_sink_handles.add(handle)
        reason = "committed" if ok else "lease_or_binding_rejected"
        return self._record(CommitDecision(ok, reason, epoch=current.epoch, scope=scope))


class MintMitmAddon:
    """Optional mitmproxy HTTP addon enforcing HttpMcpEnforcer on live proxy traffic."""

    def __init__(self, enforcer: HttpMcpEnforcer, on_block: Callable[[str], None] | None = None):
        self.enforcer = enforcer
        self.on_block = on_block

    def request(self, flow: Any) -> None:  # pragma: no cover - requires live mitmproxy flow
        headers = flow.request.headers
        method = flow.request.method.upper()
        if method in ("GET", "HEAD", "OPTIONS"):
            return
        handle = headers.get("X-Mint-Handle", "")
        data_sel = headers.get("X-Mint-Data", "")
        action = headers.get("X-Mint-Action", "submit")
        epoch_hdr = headers.get("X-Mint-Epoch")
        expected_epoch = int(epoch_hdr) if epoch_hdr and epoch_hdr.isdigit() else None
        binding = None
        if all(h in headers for h in ("X-Mint-Selector-Hash", "X-Mint-Nonce")):
            binding = DomBinding(
                etld_plus_one=extract_etld_plus_one(flow.request.pretty_url),
                selector_hash=headers["X-Mint-Selector-Hash"],
                action_class=action,
                single_use_nonce=headers["X-Mint-Nonce"],
            )
        decision = self.enforcer.authorize_http(
            handle=handle,
            method=method,
            url=flow.request.pretty_url,
            data_selector=data_sel,
            action_class=action,
            dom_binding=binding,
            expected_epoch=expected_epoch,
        )
        if not decision.allowed:
            try:
                from mitmproxy import http
                flow.response = http.Response.make(
                    403,
                    json.dumps({"error": "mint_enforcer_denied", "reason": decision.reason}).encode("utf-8"),
                    {"Content-Type": "application/json"},
                )
            except ImportError:
                pass
            if self.on_block:
                self.on_block(decision.reason)
