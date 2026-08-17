from __future__ import annotations

import unittest
from datetime import UTC, datetime

from malena.core.confirmation import ConfirmationManager, canonical_call_hash
from malena.core.models import ToolCall


class FakeClock:
    def __init__(self) -> None:
        self.value = 100.0

    def __call__(self) -> float:
        return self.value


class ConfirmationTests(unittest.TestCase):
    def test_token_is_bound_to_exact_call_and_consumed_once(self) -> None:
        manager = ConfirmationManager()
        call = ToolCall("memory.remember", {"key": "editor", "value": "Helix"})
        challenge = manager.issue(call)
        self.assertTrue(manager.consume(challenge.token, call))
        self.assertFalse(manager.consume(challenge.token, call))

    def test_changed_arguments_reject_and_consume_token(self) -> None:
        manager = ConfirmationManager()
        original = ToolCall("memory.remember", {"key": "editor", "value": "Helix"})
        changed = ToolCall("memory.remember", {"key": "editor", "value": "Vim"})
        challenge = manager.issue(original)
        self.assertFalse(manager.consume(challenge.token, changed))
        self.assertFalse(manager.consume(challenge.token, original))

    def test_expired_token_is_rejected(self) -> None:
        clock = FakeClock()
        manager = ConfirmationManager(
            ttl_seconds=5,
            monotonic=clock,
            utcnow=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        )
        call = ToolCall("memory.remember", {"key": "editor", "value": "Helix"})
        challenge = manager.issue(call)
        clock.value += 6
        self.assertFalse(manager.consume(challenge.token, call))

    def test_canonical_hash_ignores_mapping_order(self) -> None:
        left = ToolCall("test.action", {"a": 1, "b": [True, "x"]})
        right = ToolCall("test.action", {"b": [True, "x"], "a": 1})
        self.assertEqual(canonical_call_hash(left), canonical_call_hash(right))

    def test_hash_rejects_unsupported_argument_type(self) -> None:
        call = ToolCall("test.action", {"value": {1, 2}})
        with self.assertRaises(TypeError):
            canonical_call_hash(call)


if __name__ == "__main__":
    unittest.main()
