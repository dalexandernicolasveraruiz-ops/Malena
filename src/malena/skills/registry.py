from __future__ import annotations

from typing import Any, Mapping

from malena.core.ports import Skill


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: dict[str, Skill] = {}

    def register(self, skill: Skill) -> None:
        if skill.name in self._skills:
            raise ValueError(f"Habilidad duplicada: {skill.name}")
        self._skills[skill.name] = skill

    def get(self, name: str) -> Skill | None:
        return self._skills.get(name)

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._skills))

    def schemas(self) -> list[Mapping[str, Any]]:
        return [
            {
                "name": skill.name,
                "description": skill.description,
                "risk": skill.risk.value,
                "parameters": dict(skill.schema()),
            }
            for skill in sorted(self._skills.values(), key=lambda item: item.name)
        ]
