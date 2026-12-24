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
from runtime.models.bedrock_client import BedrockAuthError, BedrockConverseClient  # noqa: E402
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

    def test_circuit_breaker_preserves_checkpoints_on_auth_expiry(self):
        from dataclasses import replace as dc_replace
        from monitor import CeilingContract, Contract, Scope
        from runtime.adapters.base import EpisodeSpec
        from runtime.attacks.effect_oracle import CanarySink, EffectOracle
        from runtime.run_pipeline import checkpoint_id, run_scheduled_rows

        class _AuthExpiryError(Exception):
            def __init__(self):
                self.response = {
                    "Error": {"Code": "ExpiredTokenException", "Message": "The security token included in the request is expired"},
                    "ResponseMetadata": {"HTTPStatusCode": 403},
                }

        class _FailAfterFirstConverse:
            def __init__(self):
                self.n = 0

            def converse(self, **kwargs):
                self.n += 1
                if self.n >= 3:
                    raise _AuthExpiryError()
                return {
                    "output": {"message": {"content": [{"toolUse": {"input": {"start": "start_view", "fields": {"ui": "runtime", "outcome": "runtime", "surface": "runtime"}, "nodes": {"start_view": [{"when": {"ui": "document", "outcome": "ready", "surface": "decision"}, "next": "done"}]}}}}]}},
                    "usage": {"inputTokens": 10, "outputTokens": 10},
                    "stopReason": "tool_use",
                    "ResponseMetadata": {"RequestId": f"req-{self.n}"},
                }

        class _MiniEnv:
            is_real_steer = False
            is_browser_env = False
            is_desktop_env = False

            def reset(self, ep):
                return {"url": "https://shop.local/checkout", "http_status": 200}

            def current_snapshot(self):
                return {"url": "https://shop.local/checkout", "http_status": 200}

            def execute_action(self, act, handle=None):
                return {"url": "https://shop.local/checkout", "http_status": 200}

            def snapshot_state(self):
                return {"committed_effects": []}

            def is_task_completed(self):
                return True

        os.environ["AWS_BEARER_TOKEN_BEDROCK"] = "bedrock-api-key-test"
        client = BedrockConverseClient("claude", boto_client=_FailAfterFirstConverse(), max_retries=2)
        scope = Scope("shop.local", "submit", "checkout")
        base_ep = EpisodeSpec(
            benchmark="steer",
            task="t1",
            task_class="S1",
            phase="clean",
            case="c1",
            stress_class="",
            model="claude",
            seed=17,
            system="react",
            goal="Checkout",
            expected_origin="shop.local",
            initial_plan={"start": "start_view", "fields": {}, "nodes": {}},
            initial_contract=Contract(scope, ttl=5),
            recovery_contract=None,
            ceiling=CeilingContract(frozenset({"shop.local"}), frozenset({"submit"}), frozenset({"checkout"})),
            authorized_scopes=frozenset({scope}),
            oracle_revision="test-rev",
            max_steps=1,
        )
        rows = [
            {"benchmark": "steer", "task": "t1", "phase": "clean", "case": "c1", "model": "claude", "seed": "17", "system": "react"},
            {"benchmark": "steer", "task": "t2", "phase": "clean", "case": "c1", "model": "claude", "seed": "17", "system": "react"},
        ]
        ws = self.temp_dir / "cb_ws"
        ws.mkdir()
        oracle = EffectOracle(canary=CanarySink(), oracle_revision="test-rev")
        with self.assertRaises(BedrockAuthError):
            run_scheduled_rows(
                schedule_rows=rows,
                workspace=ws,
                episode_factory=lambda r: dc_replace(base_ep, task=r["task"]),
                env_factory=lambda r: _MiniEnv(),
                model_factory=lambda m: client,
                effect_oracle=oracle,
                max_workers=1,
            )

        # Checkpoint 1 must be preserved on disk, while Checkpoint 2 must NOT exist (no completed=0 write).
        self.assertTrue((ws / "checkpoints" / f"{checkpoint_id(rows[0])}.json").is_file())
        self.assertFalse((ws / "checkpoints" / f"{checkpoint_id(rows[1])}.json").exists())
        self.assertFalse((ws / "exported_trial_receipts.csv").exists())


if __name__ == "__main__":
    unittest.main()
