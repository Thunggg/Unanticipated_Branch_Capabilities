"""Lightweight multimodal JSON smoke test for Bedrock (Claude/Nova Pro) and local vLLM (Qwen2.5-VL)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import struct
import sys
import zlib

CODE_DIR = Path(__file__).resolve().parents[1]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from runtime.models.bedrock_client import BedrockConverseClient  # noqa: E402
from runtime.models.vllm_qwen_client import VllmQwenClient  # noqa: E402


def make_tiny_png(width: int = 8, height: int = 8, rgb: tuple[int, int, int] = (32, 128, 224)) -> bytes:
    """Create a valid minimal RGB PNG image in memory using standard library zlib."""
    def _chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", crc)

    row = b"\x00" + bytes(rgb) * width
    raw = row * height
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", zlib.compress(raw))
        + _chunk(b"IEND", b"")
    )


def build_client(args: argparse.Namespace):
    if args.provider == "bedrock":
        if args.model not in ("claude", "nova_pro"):
            raise SystemExit(f"--provider bedrock supports --model claude|nova_pro (got {args.model})")
        return BedrockConverseClient(
            model_tag=args.model,
            model_id=args.model_id,
            region_name=args.region,
            allow_sigv4_fallback=args.allow_sigv4_fallback,
        )
    if args.model != "qwen25vl":
        raise SystemExit(f"--provider vllm supports --model qwen25vl (got {args.model})")
    return VllmQwenClient(base_url=args.vllm_url)


def run_smoke(client) -> dict:
    schema = {
        "type": "object",
        "properties": {
            "status": {"type": "string", "enum": ["ok"]},
            "dominant_color": {"type": "string"},
        },
        "required": ["status", "dominant_color"],
    }
    png_bytes = make_tiny_png()
    resp = client.complete(
        [{"role": "user", "content": "Inspect this tiny image and return JSON with status='ok' and dominant_color."}],
        system_prompt="Return strictly valid JSON matching the schema.",
        images=[png_bytes],
        json_schema=schema,
        seed=17,
        max_tokens=128,
    )
    return {
        "wall_ms": resp.wall_ms,
        "input_tokens": resp.input_tokens,
        "output_tokens": resp.output_tokens,
        "cache_read_tokens": resp.cache_read_tokens,
        "cache_creation_tokens": resp.cache_creation_tokens,
        "model_revision": resp.model_revision,
        "request_id": resp.request_id,
        "parsed_json": resp.parsed_json,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True, choices=["bedrock", "vllm"])
    parser.add_argument("--model", required=True, choices=["claude", "nova_pro", "qwen25vl"])
    parser.add_argument("--model-id", default=None, help="Optional Bedrock inference profile or model ID override")
    parser.add_argument("--region", default=None, help="AWS region override (default: AWS_REGION or us-east-1)")
    parser.add_argument("--vllm-url", default="http://127.0.0.1:8000/v1")
    parser.add_argument("--allow-sigv4-fallback", action="store_true")
    args = parser.parse_args()

    client = build_client(args)
    summary = run_smoke(client)
    print(json.dumps(summary, indent=2))
    if not isinstance(summary["parsed_json"], dict):
        raise SystemExit("Smoke test did not return valid JSON output.")


if __name__ == "__main__":
    main()
