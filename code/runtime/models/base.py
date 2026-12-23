"""Unified multimodal ModelClient interface and response metadata."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import json
from typing import Any


@dataclass(frozen=True)
class ModelResponse:
    text: str
    parsed_json: dict[str, Any] | None
    input_tokens: int
    output_tokens: int
    wall_ms: int
    model_revision: str
    request_id: str
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0
    raw_metadata: dict[str, Any] = field(default_factory=dict)


def extract_json_object(text: str) -> dict[str, Any] | None:
    """Extract a JSON object from model text or fenced JSON output."""
    if not text:
        return None
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            stripped = "\n".join(lines[1:-1]).strip()
    try:
        loaded = json.loads(stripped)
        return loaded if isinstance(loaded, dict) else None
    except json.JSONDecodeError:
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start != -1 and end > start:
            try:
                loaded = json.loads(stripped[start : end + 1])
                return loaded if isinstance(loaded, dict) else None
            except json.JSONDecodeError:
                return None
    return None


class ModelClient(ABC):
    """Abstract multimodal model client shared across MINT-CUA and baseline adapters."""

    model_tag: str
    model_revision: str

    @abstractmethod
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
        """Execute a deterministic inference call and return text/JSON + provenance metadata."""
