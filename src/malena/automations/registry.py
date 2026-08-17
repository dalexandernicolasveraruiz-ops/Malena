from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from malena.automations.models import AutomationDefinition, AutomationStep
from malena.core.models import RiskLevel
from malena.core.router import normalize_text


class AutomationRegistry:
    def __init__(self) -> None:
        self._definitions: dict[str, AutomationDefinition] = {}
        self._phrases: dict[str, str] = {}

    @classmethod
    def from_directory(cls, directory: Path) -> "AutomationRegistry":
        registry = cls()
        if not directory.exists():
            return registry
        for path in sorted(directory.glob("*.toml")):
            registry.register(cls._load(path))
        return registry

    def register(self, definition: AutomationDefinition) -> None:
        if definition.id in self._definitions:
            raise ValueError(f"Automatizacion duplicada: {definition.id}")
        for phrase in definition.phrases:
            normalized = normalize_text(phrase)
            if not normalized:
                raise ValueError(
                    f"Frase vacia despues de normalizar en {definition.id}: {phrase!r}"
                )
            if normalized in self._phrases:
                raise ValueError(f"Frase duplicada entre automatizaciones: {phrase}")
            self._phrases[normalized] = definition.id
        self._definitions[definition.id] = definition

    def get(self, identifier: str) -> AutomationDefinition | None:
        return self._definitions.get(identifier)

    def match(self, phrase: str) -> AutomationDefinition | None:
        identifier = self._phrases.get(normalize_text(phrase))
        return None if identifier is None else self._definitions[identifier]

    def list_all(self) -> tuple[AutomationDefinition, ...]:
        return tuple(self._definitions[key] for key in sorted(self._definitions))

    @staticmethod
    def _load(path: Path) -> AutomationDefinition:
        with path.open("rb") as stream:
            payload = tomllib.load(stream)
        if set(payload) != {"automation", "steps"}:
            raise ValueError(f"Campos raiz desconocidos o ausentes en {path}")
        meta = payload.get("automation")
        expected_meta = {"id", "version", "description", "risk", "phrases"}
        if not isinstance(meta, dict) or set(meta) != expected_meta:
            raise ValueError(f"Campos [automation] invalidos en {path}")
        if not isinstance(meta["id"], str):
            raise TypeError(f"automation.id debe ser texto en {path}")
        if type(meta["version"]) is not int:
            raise TypeError(f"automation.version debe ser entero en {path}")
        if not isinstance(meta["description"], str):
            raise TypeError(f"automation.description debe ser texto en {path}")
        if not isinstance(meta["risk"], str):
            raise TypeError(f"automation.risk debe ser texto en {path}")
        if not isinstance(meta["phrases"], list) or not all(
            isinstance(item, str) for item in meta["phrases"]
        ):
            raise TypeError(f"automation.phrases debe ser una lista de texto en {path}")
        raw_steps = payload.get("steps")
        if not isinstance(raw_steps, list) or not raw_steps:
            raise ValueError(f"Faltan [[steps]] en {path}")
        steps: list[AutomationStep] = []
        for index, step in enumerate(raw_steps):
            if not isinstance(step, dict) or not {"action"} <= set(step) <= {
                "action",
                "arguments",
                "continue_on_error",
            }:
                raise ValueError(f"Campos invalidos en steps[{index}] de {path}")
            if not isinstance(step["action"], str):
                raise TypeError(f"steps[{index}].action debe ser texto en {path}")
            arguments = step.get("arguments", {})
            if not isinstance(arguments, dict):
                raise TypeError(f"steps[{index}].arguments debe ser un objeto en {path}")
            continue_on_error = step.get("continue_on_error", False)
            if type(continue_on_error) is not bool:
                raise TypeError(f"steps[{index}].continue_on_error debe ser booleano en {path}")
            steps.append(
                AutomationStep(
                    action=step["action"],
                    arguments=arguments,
                    continue_on_error=continue_on_error,
                )
            )
        return AutomationDefinition(
            id=meta["id"],
            version=meta["version"],
            description=meta["description"],
            risk=RiskLevel(meta["risk"]),
            phrases=tuple(meta["phrases"]),
            steps=tuple(steps),
        )
