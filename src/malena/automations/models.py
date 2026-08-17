from __future__ import annotations

import re
from collections.abc import Mapping as MappingABC
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping

from malena.core.models import RiskLevel


_IDENTIFIER = re.compile(r"^[a-z][a-z0-9]*(?:[.-][a-z0-9]+)*$")


@dataclass(frozen=True, slots=True)
class AutomationStep:
    action: str
    arguments: Mapping[str, Any]
    continue_on_error: bool = False

    def __post_init__(self) -> None:
        if not _IDENTIFIER.fullmatch(self.action):
            raise ValueError(f"Identificador de accion invalido: {self.action}")
        if not isinstance(self.arguments, MappingABC):
            raise TypeError("Los argumentos del paso deben ser un objeto")
        object.__setattr__(self, "arguments", MappingProxyType(dict(self.arguments)))


@dataclass(frozen=True, slots=True)
class AutomationDefinition:
    id: str
    version: int
    description: str
    risk: RiskLevel
    phrases: tuple[str, ...]
    steps: tuple[AutomationStep, ...]

    def __post_init__(self) -> None:
        if not _IDENTIFIER.fullmatch(self.id):
            raise ValueError(f"Identificador de automatizacion invalido: {self.id}")
        if self.version < 1:
            raise ValueError("La version debe ser positiva")
        if not self.phrases:
            raise ValueError("La automatizacion necesita al menos una frase")
        cleaned_phrases = tuple(phrase.strip() for phrase in self.phrases)
        if any(not phrase for phrase in cleaned_phrases):
            raise ValueError("Las frases de automatizacion no pueden estar vacias")
        object.__setattr__(self, "phrases", cleaned_phrases)
        if not self.steps:
            raise ValueError("La automatizacion necesita al menos un paso")
