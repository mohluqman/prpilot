"""Smoke tests for the MiMo client.

These hit a real local MiMo endpoint. They are skipped automatically if the
endpoint is unreachable so the suite stays useful in offline environments.
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import httpx  # noqa: E402

from prpilot.llm import DEFAULT_BASE_URL, MimoClient  # noqa: E402


def _endpoint_alive() -> bool:
    if os.environ.get("PRPILOT_SKIP_LIVE"):
        return False
    try:
        # Cheap reachability probe; we don't care about the status code.
        httpx.get(DEFAULT_BASE_URL.rstrip("/") + "/models", timeout=3.0)
        return True
    except Exception:
        try:
            httpx.get(DEFAULT_BASE_URL.split("/v1")[0], timeout=3.0)
            return True
        except Exception:
            return False


@unittest.skipUnless(_endpoint_alive(), "MiMo endpoint not reachable")
class MimoClientLiveTest(unittest.TestCase):
    def test_chat_returns_non_empty_content(self) -> None:
        with MimoClient() as client:
            resp = client.chat(
                [
                    {"role": "system", "content": "Reply with one short word."},
                    {"role": "user", "content": "Say: pong"},
                ],
                max_tokens=2000,
            )
        self.assertTrue(resp.content.strip(), "MiMo returned empty content")
        self.assertEqual(resp.finish_reason, "stop")
        self.assertGreater(resp.completion_tokens, 0)

    def test_reasoning_tokens_are_reported(self) -> None:
        with MimoClient() as client:
            resp = client.chat(
                [{"role": "user", "content": "What is 7 * 6? Just the number."}],
                max_tokens=2000,
            )
        self.assertTrue(resp.content.strip())
        # MiMo is a reasoning model — reasoning_tokens should be > 0.
        self.assertGreaterEqual(resp.reasoning_tokens, 1)


if __name__ == "__main__":
    unittest.main()
