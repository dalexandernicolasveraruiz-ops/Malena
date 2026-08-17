from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite
from typing import Any, Callable

from malena.core.models import ToolCall


@dataclass(frozen=True, slots=True)
class ConfirmationChallenge:
    token: str
    call_hash: str
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class _PendingConfirmation:
    call_hash: str
    deadline: float


class ConfirmationManager:
    """Issues one-shot tokens bound to the exact canonical tool call."""

    def __init__(
        self,
        *,
        ttl_seconds: float = 60.0,
        max_pending: int = 128,
        monotonic: Callable[[], float] = time.monotonic,
        utcnow: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        if type(ttl_seconds) not in {int, float} or ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        if type(max_pending) is not int or max_pending < 1:
            raise ValueError("max_pending must be a positive integer")
        self._ttl_seconds = ttl_seconds
        self._max_pending = max_pending
        self._monotonic = monotonic
        self._utcnow = utcnow
        self._pending: dict[str, _PendingConfirmation] = {}
        self._lock = threading.Lock()

    def issue(self, call: ToolCall) -> ConfirmationChallenge:
        call_hash = canonical_call_hash(call)
        current = self._monotonic()
        with self._lock:
            self._purge_expired(current)
            while len(self._pending) >= self._max_pending:
                self._pending.pop(next(iter(self._pending)))
            token = secrets.token_urlsafe(24)
            while token in self._pending:
                token = secrets.token_urlsafe(24)
            self._pending[token] = _PendingConfirmation(
                call_hash=call_hash,
                deadline=current + self._ttl_seconds,
            )
        return ConfirmationChallenge(
            token=token,
            call_hash=call_hash,
            expires_at=self._utcnow() + timedelta(seconds=self._ttl_seconds),
        )

    def consume(self, token: str, call: ToolCall) -> bool:
        if not isinstance(token, str) or not token:
            return False
        supplied_hash = canonical_call_hash(call)
        current = self._monotonic()
        with self._lock:
            pending = self._pending.pop(token, None)
            self._purge_expired(current)
        if pending is None or current >= pending.deadline:
            return False
        return hmac.compare_digest(pending.call_hash, supplied_hash)

    def _purge_expired(self, current: float) -> None:
        expired = [token for token, item in self._pending.items() if current >= item.deadline]
        for token in expired:
            self._pending.pop(token, None)


def canonical_call_hash(call: ToolCall) -> str:
    payload = {
        "name": call.name,
        "arguments": _canonical_value(call.arguments),
    }
    encoded = json.dumps(
        payload,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _canonical_value(value: Any) -> Any:
    if value is None or type(value) in {bool, int, str}:
        return value
    if type(value) is float:
        if not isfinite(value):
            raise ValueError("Non-finite numbers are not valid tool arguments")
        return value
    if isinstance(value, Mapping):
        if not all(isinstance(key, str) for key in value):
            raise TypeError("Tool argument object keys must be strings")
        return {key: _canonical_value(value[key]) for key in sorted(value)}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [_canonical_value(item) for item in value]
    raise TypeError(f"Unsupported tool argument type: {type(value).__name__}")
