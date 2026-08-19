from __future__ import annotations

import re
import unicodedata

from malena.core.models import Route, RouteKind, ToolCall, Utterance


def normalize_text(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    ascii_text = "".join(char for char in normalized if not unicodedata.combining(char))
    without_punctuation = re.sub(r"[^\w\s]", " ", ascii_text)
    return " ".join(without_punctuation.strip().split())


class DeterministicRouter:
    """Fast offline route for known, high-confidence commands."""

    _remember = re.compile(
        r"^recuerda\s+que\s+(?P<key>.+?)\s+es\s+(?P<value>.+)$",
        re.IGNORECASE,
    )
    _recall = re.compile(
        r"^(?:qu[eé]\s+)?recuerdas\s+(?:de|sobre)\s+(?P<key>.+)$",
        re.IGNORECASE,
    )
    _open = re.compile(r"^abre\s+(?:el\s+|la\s+)?(?P<app>.+)$", re.IGNORECASE)

    def route(self, utterance: Utterance) -> Route:
        text = normalize_text(utterance.text)
        surface = utterance.text.strip().strip("¿?¡!.,; ")

        if text in {"que hora es", "dime la hora", "hora", "fecha y hora"}:
            return self._tool("clock.now")

        if text in {"estado del sistema", "como esta el sistema", "uso de memoria", "estado de la pc"}:
            return self._tool("system.status")

        if text in {"ayuda", "que puedes hacer", "comandos"}:
            return self._tool("assistant.help")

        if match := self._remember.match(surface):
            return self._tool(
                "memory.remember",
                {key: value.strip() for key, value in match.groupdict().items()},
            )

        if match := self._recall.match(surface):
            return self._tool(
                "memory.recall",
                {key: value.strip() for key, value in match.groupdict().items()},
            )

        if match := self._open.match(surface):
            return self._tool(
                "application.open",
                {key: value.strip() for key, value in match.groupdict().items()},
            )

        return Route(
            kind=RouteKind.UNKNOWN,
            confidence=0.0,
            response="Todavia no conozco esa orden. Puedes decir 'ayuda' para ver mis capacidades.",
        )

    @staticmethod
    def _tool(name: str, arguments: dict[str, str] | None = None) -> Route:
        return Route(
            kind=RouteKind.TOOL,
            confidence=1.0,
            call=ToolCall(name=name, arguments=arguments or {}),
        )
