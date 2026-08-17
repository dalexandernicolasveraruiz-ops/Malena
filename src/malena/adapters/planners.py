from __future__ import annotations

from typing import Any, Mapping, Sequence

from malena.core.models import Route, RouteKind, Utterance


class OfflinePlanner:
    """Explicit fallback until a local model adapter is enabled."""

    def plan(self, utterance: Utterance, tools: Sequence[Mapping[str, Any]]) -> Route:
        return Route(
            kind=RouteKind.UNKNOWN,
            confidence=0.0,
            response="No reconozco esa orden todavia. La guardare solo si me ensenas explicitamente.",
            source="offline-fallback",
        )
