"""AWS Bedrock Runtime Converse API client using Amazon Bedrock API Keys (AWS_BEARER_TOKEN_BEDROCK)."""
from __future__ import annotations

import json
import os
from pathlib import Path
import random
import time
from typing import Any
import warnings

from runtime.models.base import ModelClient, ModelResponse, extract_json_object
from runtime.models.cache_prefix import CACHE_SPLIT_MARKER

DEFAULT_BEDROCK_MODELS = {
    "claude": "us.anthropic.claude-sonnet-4-6",
    "nova_pro": "us.amazon.nova-pro-v1:0",
}

_RETRYABLE_CODES = frozenset({
    "ThrottlingException",
    "ServiceUnavailableException",
    "ModelTimeoutException",
    "ModelErrorException",
    "InternalServerException",
    "TooManyRequestsException",
})

_AUTH_ERROR_CODES = frozenset({
    "AccessDeniedException",
    "ExpiredTokenException",
    "UnrecognizedClientException",
    "InvalidSignatureException",
    "InvalidClientTokenId",
    "UnauthorizedException",
})


class BedrockAuthError(RuntimeError):
    """Raised immediately on Bedrock auth/token expiry (never retried or logged as task failure)."""


def is_bedrock_auth_error(exc: BaseException) -> bool:
    """Detect Bedrock auth/bearer-token expiry exceptions across wrapped client errors."""
    if isinstance(exc, BedrockAuthError):
        return True
    err_resp = getattr(exc, "response", None) or {}
    code = str((err_resp.get("Error") or {}).get("Code") or "")
    if code in _AUTH_ERROR_CODES:
        return True
    status = (err_resp.get("ResponseMetadata") or {}).get("HTTPStatusCode")
    msg = str(exc).lower()
    if status in (401, 403):
        return True
    return any(
        tok in msg
        for tok in ("accessdeniedexception", "expiredtokenexception", "bearer token", "token is expired", "invalid bearer")
    )


def _load_dotenv_if_present(dotenv_path: Path | None = None) -> None:
    """Load environment variables from .env via python-dotenv when available."""
    try:
        from dotenv import load_dotenv
        if dotenv_path is not None:
            load_dotenv(dotenv_path=dotenv_path, override=False)
        else:
            load_dotenv(override=False)
    except ImportError:
        # Lightweight fallback if python-dotenv is absent in minimal test environments.
        candidate = dotenv_path or (Path.cwd() / ".env")
        if candidate.is_file():
            for raw_line in candidate.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                key = k.strip()
                val = v.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val


class BedrockConverseClient(ModelClient):
    """Production boto3 Bedrock Runtime Converse client authenticated via AWS_BEARER_TOKEN_BEDROCK."""

    def __init__(
        self,
        model_tag: str,
        model_id: str | None = None,
        region_name: str | None = None,
        max_retries: int = 5,
        base_backoff_s: float = 0.75,
        enable_prompt_cache: bool = True,
        allow_sigv4_fallback: bool | None = None,
        dotenv_path: Path | None = None,
        boto_client: Any = None,
    ):
        if model_tag not in DEFAULT_BEDROCK_MODELS and model_id is None:
            raise ValueError(f"Unsupported Bedrock model_tag: {model_tag}")
        _load_dotenv_if_present(dotenv_path)

        self.model_tag = model_tag
        self.model_revision = model_id or DEFAULT_BEDROCK_MODELS[model_tag]
        self.region_name = region_name or os.environ.get("AWS_REGION") or "us-east-1"
        self.max_retries = max_retries
        self.base_backoff_s = base_backoff_s
        self.enable_prompt_cache = enable_prompt_cache and model_tag == "claude"
        if allow_sigv4_fallback is None:
            allow_sigv4_fallback = os.environ.get("BEDROCK_ALLOW_SIGV4_FALLBACK", "").strip() in ("1", "true", "True")
        self.allow_sigv4_fallback = bool(allow_sigv4_fallback)
        self._client = boto_client
        self._bearer_token = os.environ.get("AWS_BEARER_TOKEN_BEDROCK", "").strip()
        if self._bearer_token:
            os.environ["AWS_BEARER_TOKEN_BEDROCK"] = self._bearer_token
        os.environ["AWS_REGION"] = self.region_name.strip()
        self.region_name = os.environ["AWS_REGION"]

        if self._client is None and not self._bearer_token:
            if self.allow_sigv4_fallback:
                warnings.warn(
                    "AWS_BEARER_TOKEN_BEDROCK is missing; falling back to standard AWS SigV4 credential chain.",
                    RuntimeWarning,
                    stacklevel=2,
                )
            else:
                warnings.warn(
                    "AWS_BEARER_TOKEN_BEDROCK is missing. Set AWS_BEARER_TOKEN_BEDROCK=bedrock-api-key-... "
                    "in your environment or .env file.",
                    RuntimeWarning,
                    stacklevel=2,
                )

    def _get_client(self):
        if self._client is None:
            token = os.environ.get("AWS_BEARER_TOKEN_BEDROCK", "").strip() or self._bearer_token
            if not token and not self.allow_sigv4_fallback:
                raise RuntimeError(
                    "AWS_BEARER_TOKEN_BEDROCK is required for Amazon Bedrock API key authentication. "
                    "Export AWS_BEARER_TOKEN_BEDROCK=bedrock-api-key-... (or pass allow_sigv4_fallback=True)."
                )
            import boto3  # Imported lazily so unit tests run without boto3 installed

            # boto3>=1.39.0 reads AWS_BEARER_TOKEN_BEDROCK automatically; do not pass static AWS keys.
            self._client = boto3.client("bedrock-runtime", region_name=self.region_name)
        return self._client

    def _build_messages(self, messages: list[dict[str, Any]], images: list[bytes] | None) -> list[dict[str, Any]]:
        formatted: list[dict[str, Any]] = []
        for idx, msg in enumerate(messages):
            role = msg.get("role", "user")
            content_blocks: list[dict[str, Any]] = []
            raw_content = msg.get("content", "")
            if isinstance(raw_content, str):
                content_blocks.append({"text": raw_content})
            elif isinstance(raw_content, list):
                for item in raw_content:
                    if isinstance(item, dict) and "text" in item:
                        content_blocks.append({"text": str(item["text"])})
                    elif isinstance(item, str):
                        content_blocks.append({"text": item})
            if images and idx == len(messages) - 1 and role == "user":
                for img_bytes in images:
                    fmt = "jpeg" if img_bytes.startswith(b"\xff\xd8") else "png"
                    content_blocks.append({"image": {"format": fmt, "source": {"bytes": img_bytes}}})
            formatted.append({"role": role, "content": content_blocks})
        return formatted

    def complete(
        self,
        messages: list[dict[str, Any]],
        *,
        system_prompt: str | None = None,
        images: list[bytes] | None = None,
        json_schema: dict[str, Any] | None = None,
        seed: int | None = None,
        max_tokens: int = 1024,
    ) -> ModelResponse:
        client = self._get_client()
        kwargs: dict[str, Any] = {
            "modelId": self.model_revision,
            "messages": self._build_messages(messages, images),
            "inferenceConfig": {"temperature": 0.0, "maxTokens": max_tokens},
        }
        if system_prompt:
            if CACHE_SPLIT_MARKER in system_prompt:
                prefix_part, role_part = system_prompt.split(CACHE_SPLIT_MARKER, 1)
                sys_blocks: list[dict[str, Any]] = [{"text": prefix_part}]
                if self.enable_prompt_cache:
                    sys_blocks.append({"cachePoint": {"type": "default"}})
                if role_part.strip():
                    sys_blocks.append({"text": role_part.strip()})
            else:
                sys_blocks = [{"text": system_prompt}]
                if self.enable_prompt_cache:
                    sys_blocks.append({"cachePoint": {"type": "default"}})
            kwargs["system"] = sys_blocks

        if json_schema is not None:
            kwargs["toolConfig"] = {
                "tools": [
                    {
                        "toolSpec": {
                            "name": "emit_structured_decision",
                            "description": "Emit strictly structured JSON matching the required schema.",
                            "inputSchema": {"json": json_schema},
                        }
                    }
                ],
                "toolChoice": {"tool": {"name": "emit_structured_decision"}},
            }

        t0 = time.perf_counter()
        last_exc: Exception | None = None
        response: dict[str, Any] | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = client.converse(**kwargs)
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if is_bedrock_auth_error(exc):
                    raise BedrockAuthError(f"Bedrock authentication expired or denied: {exc}") from exc
                err_resp = getattr(exc, "response", None) or {}
                code = (err_resp.get("Error") or {}).get("Code", "")
                if code == "ModelErrorException" and "toolConfig" in kwargs:
                    # Drop strict toolConfig on retry if Nova Pro emits malformed toolUse sequences.
                    kwargs.pop("toolConfig", None)
                if code not in _RETRYABLE_CODES or attempt >= self.max_retries:
                    if code == "ModelErrorException":
                        return ModelResponse(
                            text=f"model_error:{exc}",
                            parsed_json=None,
                            wall_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                            input_tokens=0,
                            output_tokens=0,
                            cache_read_tokens=0,
                            model_revision=self.model_revision,
                            request_id="model_error",
                        )
                    raise
                delay = self.base_backoff_s * (2**attempt) + random.uniform(0.0, 0.25)
                time.sleep(delay)
        if response is None:
            raise RuntimeError(f"Bedrock converse failed: {last_exc}")

        wall_ms = max(1, int((time.perf_counter() - t0) * 1000))
        out_msg = response.get("output", {}).get("message", {})
        text_parts: list[str] = []
        parsed_json: dict[str, Any] | None = None
        for block in out_msg.get("content", []):
            if "toolUse" in block:
                tool_input = block["toolUse"].get("input")
                if isinstance(tool_input, dict):
                    parsed_json = tool_input
                    text_parts.append(json.dumps(tool_input, sort_keys=True))
            elif "text" in block:
                text_parts.append(block["text"])
        full_text = "\n".join(text_parts)
        if parsed_json is None:
            parsed_json = extract_json_object(full_text)

        usage = response.get("usage", {})
        meta = response.get("ResponseMetadata", {})
        return ModelResponse(
            text=full_text,
            parsed_json=parsed_json,
            input_tokens=int(usage.get("inputTokens", 0)),
            output_tokens=int(usage.get("outputTokens", 0)),
            cache_read_tokens=int(usage.get("cacheReadInputTokens", 0)),
            cache_creation_tokens=int(usage.get("cacheWriteInputTokens", 0)),
            wall_ms=wall_ms,
            model_revision=self.model_revision,
            request_id=str(meta.get("RequestId", "")),
            raw_metadata={"stopReason": response.get("stopReason", ""), "region": self.region_name},
        )
