from __future__ import annotations

import os
import shutil
import subprocess
import unicodedata
from collections.abc import Mapping as MappingABC
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from malena.core.models import ActionResult, RiskLevel
from malena.core.ports import CommandRunner, MemoryStore
from malena.skills.registry import SkillRegistry


def _require_no_arguments(arguments: Mapping[str, Any]) -> Mapping[str, Any]:
    if not isinstance(arguments, MappingABC):
        raise TypeError("Los argumentos deben ser un objeto")
    if arguments:
        raise ValueError("Esta habilidad no acepta argumentos")
    return {}


def _require_fields(
    arguments: Mapping[str, Any], required: set[str]
) -> dict[str, Any]:
    if not isinstance(arguments, MappingABC):
        raise TypeError("Los argumentos deben ser un objeto")
    keys = set(arguments)
    if not all(isinstance(key, str) for key in keys):
        raise TypeError("Los nombres de argumentos deben ser texto")
    missing = required - keys
    extra = keys - required
    if missing:
        raise ValueError(f"Faltan argumentos: {', '.join(sorted(missing))}")
    if extra:
        raise ValueError(f"Argumentos desconocidos: {', '.join(sorted(extra))}")
    return dict(arguments)


def _required_text(arguments: Mapping[str, Any], name: str, *, maximum: int) -> str:
    value = arguments[name]
    if not isinstance(value, str):
        raise TypeError(f"{name} debe ser texto")
    cleaned = unicodedata.normalize("NFKC", value).strip()
    if not cleaned:
        raise ValueError(f"{name} no puede estar vacio")
    if len(cleaned) > maximum:
        raise ValueError(f"{name} excede el limite permitido")
    return cleaned


class ClockSkill:
    name = "clock.now"
    description = "Obtiene la fecha y hora local actual"
    risk = RiskLevel.READ_ONLY

    def schema(self) -> Mapping[str, Any]:
        return {"type": "object", "properties": {}, "additionalProperties": False}

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]:
        return _require_no_arguments(arguments)

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult:
        now = datetime.now().astimezone()
        return ActionResult(True, f"Son las {now:%H:%M} del {now:%d/%m/%Y}.")


class SystemStatusSkill:
    name = "system.status"
    description = "Consulta carga y memoria disponible sin modificar el sistema"
    risk = RiskLevel.READ_ONLY

    def schema(self) -> Mapping[str, Any]:
        return {"type": "object", "properties": {}, "additionalProperties": False}

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]:
        return _require_no_arguments(arguments)

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult:
        memory = self._memory_status()
        load = os.getloadavg()[0]
        message = (
            f"Carga de un minuto: {load:.2f}. "
            f"Memoria disponible: {memory['available_gib']:.1f} de {memory['total_gib']:.1f} GiB."
        )
        return ActionResult(True, message, memory)

    @staticmethod
    def _memory_status() -> dict[str, float]:
        values: dict[str, int] = {}
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            key, raw = line.split(":", 1)
            values[key] = int(raw.strip().split()[0])
        divisor = 1024 * 1024
        return {
            "total_gib": values["MemTotal"] / divisor,
            "available_gib": values["MemAvailable"] / divisor,
        }


class HelpSkill:
    name = "assistant.help"
    description = "Enumera las habilidades registradas"
    risk = RiskLevel.READ_ONLY

    def __init__(self, registry: SkillRegistry) -> None:
        self._registry = registry

    def schema(self) -> Mapping[str, Any]:
        return {"type": "object", "properties": {}, "additionalProperties": False}

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]:
        return _require_no_arguments(arguments)

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult:
        names = ", ".join(self._registry.names())
        return ActionResult(True, f"Habilidades disponibles: {names}.")


class RememberSkill:
    name = "memory.remember"
    description = "Guarda un dato aprobado por el usuario"
    risk = RiskLevel.MEDIUM

    def __init__(self, memory: MemoryStore) -> None:
        self._memory = memory

    def schema(self) -> Mapping[str, Any]:
        return {
            "type": "object",
            "properties": {"key": {"type": "string"}, "value": {"type": "string"}},
            "required": ["key", "value"],
            "additionalProperties": False,
        }

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]:
        fields = _require_fields(arguments, {"key", "value"})
        key = _required_text(fields, "key", maximum=200)
        value = _required_text(fields, "value", maximum=2_000)
        return {"key": key, "value": value}

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult:
        self._memory.remember(arguments["key"], arguments["value"], source="explicit")
        return ActionResult(True, f"Recordare que {arguments['key']} es {arguments['value']}.")


class RecallSkill:
    name = "memory.recall"
    description = "Busca un dato guardado explicitamente"
    risk = RiskLevel.READ_ONLY

    def __init__(self, memory: MemoryStore) -> None:
        self._memory = memory

    def schema(self) -> Mapping[str, Any]:
        return {
            "type": "object",
            "properties": {"key": {"type": "string"}},
            "required": ["key"],
            "additionalProperties": False,
        }

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]:
        fields = _require_fields(arguments, {"key"})
        key = _required_text(fields, "key", maximum=200)
        return {"key": key}

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult:
        value = self._memory.recall(arguments["key"])
        if value is None:
            return ActionResult(False, f"No recuerdo nada sobre {arguments['key']}.")
        return ActionResult(True, f"Recuerdo que {arguments['key']} es {value}.")


class SubprocessRunner:
    def run(self, argv: Sequence[str], *, timeout: float) -> ActionResult:
        try:
            completed = subprocess.run(
                list(argv),
                check=False,
                capture_output=True,
                text=True,
                timeout=timeout,
                shell=False,
            )
        except subprocess.TimeoutExpired:
            return ActionResult(False, "La accion excedio el tiempo permitido")
        except OSError:
            return ActionResult(False, "No pude iniciar la accion permitida")
        if completed.returncode != 0:
            return ActionResult(False, f"La accion fallo con codigo {completed.returncode}")
        return ActionResult(True, "Accion ejecutada correctamente")


class ApplicationOpenSkill:
    name = "application.open"
    description = "Abre una aplicacion conocida mediante Omarchy"
    risk = RiskLevel.LOW

    _application_arguments = {
        "navegador": ("launch", "browser"),
        "brave": ("launch", "browser"),
        "browser": ("launch", "browser"),
        "terminal": ("launch", "terminal"),
    }

    def __init__(self, runner: CommandRunner, executable: str | None) -> None:
        self._runner = runner
        self._executable = executable

    def schema(self) -> Mapping[str, Any]:
        return {
            "type": "object",
            "properties": {
                "app": {"type": "string", "enum": sorted(self._application_arguments)}
            },
            "required": ["app"],
            "additionalProperties": False,
        }

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]:
        fields = _require_fields(arguments, {"app"})
        app = _required_text(fields, "app", maximum=50).casefold()
        if app not in self._application_arguments:
            choices = ", ".join(sorted(self._application_arguments))
            raise ValueError(f"Aplicacion desconocida. Opciones: {choices}")
        return {"app": app}

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult:
        if self._executable is None:
            return ActionResult(False, "No se encontro el comando omarchy")
        argv = (self._executable, *self._application_arguments[arguments["app"]])
        result = self._runner.run(argv, timeout=10)
        if result.success:
            return ActionResult(True, f"Abriendo {arguments['app']}.")
        return result


def build_registry(
    memory: MemoryStore,
    runner: CommandRunner | None = None,
    *,
    omarchy_executable: str | None = None,
) -> SkillRegistry:
    registry = SkillRegistry()
    registry.register(ClockSkill())
    registry.register(SystemStatusSkill())
    registry.register(RememberSkill(memory))
    registry.register(RecallSkill(memory))
    executable = omarchy_executable if omarchy_executable is not None else shutil.which("omarchy")
    registry.register(ApplicationOpenSkill(runner or SubprocessRunner(), executable))
    registry.register(HelpSkill(registry))
    return registry
