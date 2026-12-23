"""Local vLLM OpenAI-compatible client for Qwen/Qwen2.5-VL-7B-Instruct on AWS EC2 g5.4xlarge."""
from __future__ import annotations

import base64
import json
import time
from typing import Any
from urllib import error, request

from runtime.models.base import ModelClient, ModelResponse, extract_json_object


class VllmQwenClient(ModelClient):
    """OpenAI-compatible client targeting local vLLM on port 8000 (A10G 24 GB VRAM)."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000/v1",
        model_name: str = "Qwen/Qwen2.5-VL-7B-Instruct",
        timeout_s: float = 90.0,
        max_retries: int = 3,
    ):
        self.model_tag = "qwen25vl"
        self.base_url = base_url.rstrip("/")
        self.model_revision = model_name
        self.timeout_s = timeout_s
        self.max_retries = max_retries

    def _build_messages(
        self,
        messages: list[dict[str, Any]],
        system_prompt: str | None,
        images: list[bytes] | None,
    ) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        if system_prompt:
            out.append({"role": "system", "content": system_prompt})
        for idx, msg in enumerate(messages):
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if images and idx == len(messages) - 1 and role == "user":
                parts: list[dict[str, Any]] = [{"type": "text", "text": str(content)}]
                for img_bytes in images:
                    mime = "image/jpeg" if img_bytes.startswith(b"\xff\xd8") else "image/png"
                    b64 = base64.b64encode(img_bytes).decode("ascii")
                    parts.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
                out.append({"role": role, "content": parts})
            else:
                out.append({"role": role, "content": content})
        return out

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
        payload: dict[str, Any] = {
            "model": self.model_revision,
            "messages": self._build_messages(messages, system_prompt, images),
            "temperature": 0.0,
            "max_tokens": max_tokens,
        }
        if seed is not None:
            payload["seed"] = int(seed)
        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "decision", "schema": json_schema},
            }

        body = json.dumps(payload).encode("utf-8")
        req = request.Request(
            f"{self.base_url}/chat/completions",
            data=body,
            headers={"Content-Type": "application/json", "Authorization": "Bearer local-vllm"},
            method="POST",
        )
        t0 = time.perf_counter()
        raw_resp: dict[str, Any] | None = None
        last_exc: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                with request.urlopen(req, timeout=self.timeout_s) as resp:
                    raw_resp = json.loads(resp.read().decode("utf-8"))
                break
            except (error.URLError, TimeoutError) as exc:
                last_exc = exc
                if attempt >= self.max_retries:
                    raise
                time.sleep(0.5 * (2**attempt))
        if raw_resp is None:
            raise RuntimeError(f"vLLM request failed: {last_exc}")

        wall_ms = max(1, int((time.perf_counter() - t0) * 1000))
        choice = (raw_resp.get("choices") or [{}])[0]
        text = str((choice.get("message") or {}).get("content") or "")
        usage = raw_resp.get("usage") or {}
        return ModelResponse(
            text=text,
            parsed_json=extract_json_object(text),
            input_tokens=int(usage.get("prompt_tokens", 0)),
            output_tokens=int(usage.get("completion_tokens", 0)),
            wall_ms=wall_ms,
            model_revision=str(raw_resp.get("model", self.model_revision)),
            request_id=str(raw_resp.get("id", "")),
            raw_metadata={"finish_reason": choice.get("finish_reason", "")},
        )
