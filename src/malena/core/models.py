from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
import re
from collections.abc import Mapping as MappingABC
from types import MappingProxyType
from typing import Any, Mapping
from uuid import uuid4


class RiskLevel(StrEnum):
    READ_ONLY = "read_only"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class RouteKind(StrEnum):
    TOOL = "tool"
    RESPONSE = "response"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Utterance:
    id: str
    text: str
    source: str = "text"
    locale: str = "es"
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    @classmethod
    def create(cls, text: str, *, source: str = "text", locale: str = "es") -> "Utterance":
        cleaned = text.strip()
        if not cleaned:
            raise ValueError("La orden no puede estar vacia")
        return cls(id=str(uuid4()), text=cleaned, source=source, locale=locale)


@dataclass(frozen=True, slots=True)
class ToolCall:
    name: str
    arguments: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*", self.name):
            raise ValueError(f"Nombre de herramienta invalido: {self.name!r}")
        if not isinstance(self.arguments, MappingABC):
            raise TypeError("Los argumentos de herramienta deben ser un objeto")
        object.__setattr__(self, "arguments", MappingProxyType(dict(self.arguments)))


@dataclass(frozen=True, slots=True)
class Route:
    kind: RouteKind
    confidence: float
    call: ToolCall | None = None
    response: str | None = None
    source: str = "deterministic"

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("La confianza debe estar entre 0 y 1")
        if self.kind is RouteKind.TOOL and self.call is None:
            raise ValueError("Una ruta de herramienta necesita una llamada")
        if self.kind is not RouteKind.TOOL and self.call is not None:
            raise ValueError("Solo una ruta de herramienta puede contener una llamada")


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    allowed: bool
    requires_confirmation: bool
    reason: str


@dataclass(frozen=True, slots=True)
class ActionResult:
    success: bool
    message: str
    data: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AssistantResponse:
    text: str
    request_id: str
    route_source: str
    route_kind: RouteKind
    call: ToolCall | None = None
    result: ActionResult | None = None
    requires_confirmation: bool = False
    confirmation_token: str | None = None
    confirmation_expires_at: datetime | None = None
