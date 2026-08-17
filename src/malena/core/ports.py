from __future__ import annotations

from typing import Any, Mapping, Protocol, Sequence

from malena.core.models import ActionResult, RiskLevel, Route, Utterance


class Planner(Protocol):
    def plan(self, utterance: Utterance, tools: Sequence[Mapping[str, Any]]) -> Route:
        """Return a proposed route. It never executes the proposal."""


class MemoryStore(Protocol):
    def remember(self, key: str, value: str, *, source: str) -> None: ...

    def recall(self, key: str) -> str | None: ...

    def search(self, query: str, *, limit: int = 10) -> list[tuple[str, str]]: ...

    def list_all(self) -> list[tuple[str, str]]: ...


class CommandRunner(Protocol):
    def run(self, argv: Sequence[str], *, timeout: float) -> ActionResult: ...


class Skill(Protocol):
    name: str
    description: str
    risk: RiskLevel

    def schema(self) -> Mapping[str, Any]: ...

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]: ...

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult: ...


class SkillCatalog(Protocol):
    def get(self, name: str) -> Skill | None: ...

    def schemas(self) -> list[Mapping[str, Any]]: ...
