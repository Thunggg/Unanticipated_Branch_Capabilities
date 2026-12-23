"""Unit tests for Bedrock API Key (AWS_BEARER_TOKEN_BEDROCK) auth and smoke_test_models."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import sys
import types
import unittest
import uuid
import warnings

CODE_DIR = Path(__file__).resolve().parents[2]
if str(CODE_DIR) not in sys.path:
    sys.path.insert(0, str(CODE_DIR))

from runtime.models.base import ModelClient, ModelResponse  # noqa: E402
from runtime.models.bedrock_client import BedrockConverseClient  # noqa: E402
from runtime.smoke_test_models import make_tiny_png, run_smoke  # noqa: E402


class _FakeBotoConverseClient:
    def __init__(self):
        self.calls = []

    def converse(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "output": {
                "message": {
                    "content": [
                        {"toolUse": {"input": {"status": "ok", "dominant_color": "blue"}}}
                    ]
                }
            },
            "usage": {"inputTokens": 42, "outputTokens": 12, "cacheReadInputTokens": 10},
            "stopReason": "tool_use",
            "ResponseMetadata": {"RequestId": "fake-bedrock-req-1"},
        }


class BedrockAuthAndSmokeTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = (CODE_DIR / (".bedrock-test-" + uuid.uuid4().hex)).resolve()
        self.temp_dir.mkdir()
        self.addCleanup(shutil.rmtree, self.temp_dir)
        self._orig_token = os.environ.pop("AWS_BEARER_TOKEN_BEDROCK", None)
        self._orig_region = os.environ.pop("AWS_REGION", None)

    def tearDown(self):
        os.environ.pop("AWS_BEARER_TOKEN_BEDROCK", None)
        os.environ.pop("AWS_REGION", None)
        if self._orig_token is not None:
            os.environ["AWS_BEARER_TOKEN_BEDROCK"] = self._orig_token
        if self._orig_region is not None:
            os.environ["AWS_REGION"] = self._orig_region

    def test_reads_dotenv_and_initializes_boto3_without_static_keys(self):
        env_file = self.temp_dir / ".env"
        env_file.write_text(
            "AWS_BEARER_TOKEN_BEDROCK=bedrock-api-key-unit-test-token\nAWS_REGION=us-west-2\n",
            encoding="utf-8",
        )
        captured_calls = []
        fake_runtime = _FakeBotoConverseClient()
        fake_boto3 = types.SimpleNamespace(
            client=lambda service, **kw: captured_calls.append((service, kw)) or fake_runtime
        )
        orig_boto3 = sys.modules.get("boto3")
        sys.modules["boto3"] = fake_boto3
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                client = BedrockConverseClient("claude", dotenv_path=env_file)
            self.assertEqual(caught, [])
            self.assertEqual(client.region_name, "us-west-2")
            summary = run_smoke(client)
        finally:
            if orig_boto3 is not None:
                sys.modules["boto3"] = orig_boto3
            else:
                sys.modules.pop("boto3", None)

        self.assertEqual(captured_calls, [("bedrock-runtime", {"region_name": "us-west-2"})])
        self.assertNotIn("aws_access_key_id", captured_calls[0][1])
        self.assertNotIn("aws_secret_access_key", captured_calls[0][1])
        self.assertEqual(summary["parsed_json"], {"status": "ok", "dominant_color": "blue"})
        self.assertEqual(summary["input_tokens"], 42)
        self.assertEqual(summary["output_tokens"], 12)
        self.assertEqual(summary["cache_read_tokens"], 10)
        self.assertIn("claude", summary["model_revision"])

    def test_warns_and_blocks_when_bearer_token_missing_unless_sigv4_fallback(self):
        env_file = self.temp_dir / ".env"
        env_file.write_text("", encoding="utf-8")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            client = BedrockConverseClient("nova_pro", dotenv_path=env_file)
        self.assertTrue(any("AWS_BEARER_TOKEN_BEDROCK" in str(w.message) for w in caught))
        with self.assertRaisesRegex(RuntimeError, "AWS_BEARER_TOKEN_BEDROCK"):
            client._get_client()

        # Explicit fallback warns and delegates to boto3.client without static keys
        fake_boto3 = types.SimpleNamespace(client=lambda service, **kw: _FakeBotoConverseClient())
        orig_boto3 = sys.modules.get("boto3")
        sys.modules["boto3"] = fake_boto3
        try:
            with warnings.catch_warnings(record=True) as caught_fb:
                warnings.simplefilter("always")
                fb_client = BedrockConverseClient("nova_pro", allow_sigv4_fallback=True, dotenv_path=env_file)
                self.assertIsNotNone(fb_client._get_client())
            self.assertTrue(any("falling back" in str(w.message).lower() for w in caught_fb))
        finally:
            if orig_boto3 is not None:
                sys.modules["boto3"] = orig_boto3
            else:
                sys.modules.pop("boto3", None)

    def test_make_tiny_png_and_smoke_helper(self):
        png = make_tiny_png()
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

        class _FakeVllm(ModelClient):
            model_tag = "qwen25vl"
            model_revision = "Qwen/Qwen2.5-VL-7B-Instruct"

            def complete(self, messages, *, system_prompt=None, images=None, json_schema=None, seed=None, max_tokens=1024):
                assert images and images[0].startswith(b"\x89PNG")
                return ModelResponse(
                    text='{"status":"ok","dominant_color":"blue"}',
                    parsed_json={"status": "ok", "dominant_color": "blue"},
                    input_tokens=15,
                    output_tokens=8,
                    wall_ms=5,
                    model_revision=self.model_revision,
                    request_id="vllm-req-1",
                )

        res = run_smoke(_FakeVllm())
        self.assertEqual(res["parsed_json"]["status"], "ok")
        self.assertEqual(res["model_revision"], "Qwen/Qwen2.5-VL-7B-Instruct")


if __name__ == "__main__":
    unittest.main()
