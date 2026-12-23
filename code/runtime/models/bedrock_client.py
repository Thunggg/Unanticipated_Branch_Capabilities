"""AWS Bedrock Runtime Converse API client for Claude Sonnet and Amazon Nova Pro."""
from __future__ import annotations

import json
import random
import time
from typing import Any

from runtime.models.base import ModelClient, ModelResponse, extract_json_object

DEFAULT_BEDROCK_MODELS = {
    "claude": "us.anthropic.claude-3-7-sonnet-20250219-v1:0",
    "nova_pro": "us.amazon.nova-pro-v1:0",
}

_RETRYABLE_CODES = frozenset({
    "ThrottlingException",
    "ServiceUnavailableException",
    "ModelTimeoutException",
    "InternalServerException",
    "TooManyRequestsException",
})


class BedrockConverseClient(ModelClient):
    """Production boto3 Bedrock Runtime Converse client using EC2 IAM Role credentials."""

    def __init__(
        self,
        model_tag: str,
        model_id: str | None = None,
        region_name: str = "us-east-1",
        max_retries: int = 5,
        base_backoff_s: float = 0.75,
        enable_prompt_cache: bool = True,
        boto_client: Any = None,
    ):
        if model_tag not in DEFAULT_BEDROCK_MODELS and model_id is None:
            raise ValueError(f"Unsupported Bedrock model_tag: {model_tag}")
        self.model_tag = model_tag
        self.model_revision = model_id or DEFAULT_BEDROCK_MODELS[model_tag]
        self.region_name = region_name
        self.max_retries = max_retries
        self.base_backoff_s = base_backoff_s
        self.enable_prompt_cache = enable_prompt_cache and model_tag == "claude"
        self._client = boto_client

    def _get_client(self):
        if self._client is None:
            import boto3  # Imported lazily so unit tests run without boto3 installed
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
            sys_blocks: list[dict[str, Any]] = [{"text": system_prompt}]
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
                code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
                if code not in _RETRYABLE_CODES or attempt >= self.max_retries:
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
