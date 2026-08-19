from __future__ import annotations

import unittest
from typing import Any, Mapping

from malena.core.confirmation import ConfirmationManager
from malena.core.models import ActionResult, RiskLevel, Route, RouteKind, ToolCall, Utterance
from malena.core.orchestrator import Orchestrator
from malena.core.policy import PolicyEngine
from malena.core.router import DeterministicRouter, normalize_text


class UtteranceTests(unittest.TestCase):
    def test_rejects_empty_text(self) -> None:
        with self.assertRaises(ValueError):
            Utterance.create("   ")

    def test_assigns_request_id(self) -> None:
        utterance = Utterance.create("hola")
        self.assertTrue(utterance.id)
        self.assertEqual(utterance.text, "hola")


class RouterTests(unittest.TestCase):
    def setUp(self) -> None:
        self.router = DeterministicRouter()

    def test_normalizes_accents_and_spaces(self) -> None:
        self.assertEqual(normalize_text("  ¿QUE   HORA  ES? "), "que hora es")

    def test_routes_time(self) -> None:
        route = self.router.route(Utterance.create("Que hora es"))
        self.assertEqual(route.kind, RouteKind.TOOL)
        self.assertEqual(route.call.name, "clock.now")

    def test_routes_explicit_memory(self) -> None:
        route = self.router.route(Utterance.create("recuerda que mi navegador es Brave"))
        self.assertEqual(route.call.name, "memory.remember")
        self.assertEqual(route.call.arguments["key"], "mi navegador")
        self.assertEqual(route.call.arguments["value"], "Brave")

    def test_routes_memory_recall_with_spanish_accent(self) -> None:
        route = self.router.route(Utterance.create("¿Qué recuerdas sobre mi editor?"))
        self.assertEqual(route.kind, RouteKind.TOOL)
        self.assertEqual(route.call.name, "memory.recall")
        self.assertEqual(route.call.arguments["key"], "mi editor")

    def test_preserves_accents_and_case_in_memory_values(self) -> None:
        route = self.router.route(Utterance.create("Recuerda que mi café es Bogotá."))
        self.assertEqual(route.call.arguments["key"], "mi café")
        self.assertEqual(route.call.arguments["value"], "Bogotá")

    def test_accepts_spanish_question_punctuation(self) -> None:
        route = self.router.route(Utterance.create("¿Qué hora es?"))
        self.assertEqual(route.call.name, "clock.now")

    def test_unknown_does_not_propose_tool(self) -> None:
        route = self.router.route(Utterance.create("escribe una novela"))
        self.assertEqual(route.kind, RouteKind.UNKNOWN)
        self.assertIsNone(route.call)


class PolicyTests(unittest.TestCase):
    def test_read_only_is_allowed(self) -> None:
        decision = PolicyEngine().evaluate(RiskLevel.READ_ONLY)
        self.assertTrue(decision.allowed)
        self.assertFalse(decision.requires_confirmation)

    def test_medium_requires_confirmation(self) -> None:
        decision = PolicyEngine().evaluate(RiskLevel.MEDIUM)
        self.assertTrue(decision.allowed)
        self.assertTrue(decision.requires_confirmation)

    def test_high_is_denied(self) -> None:
        decision = PolicyEngine().evaluate(RiskLevel.HIGH)
        self.assertFalse(decision.allowed)


class FakeSkill:
    description = "test"

    def __init__(
        self,
        *,
        name: str = "test.action",
        risk: RiskLevel = RiskLevel.READ_ONLY,
        fail: bool = False,
    ) -> None:
        self.name = name
        self.risk = risk
        self.executions = 0
        self.fail = fail

    def schema(self) -> Mapping[str, Any]:
        return {"type": "object"}

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]:
        return arguments

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult:
        self.executions += 1
        if self.fail:
            raise RuntimeError("private failure")
        return ActionResult(True, "ok")


class FakeSkills:
    def __init__(self, skill: FakeSkill) -> None:
        self.skill = skill

    def get(self, name: str) -> FakeSkill | None:
        return self.skill if name == self.skill.name else None

    def schemas(self) -> list[Mapping[str, Any]]:
        return [{"name": self.skill.name}]


class FixedPlanner:
    def __init__(self, route: Route | None = None, *, fail: bool = False) -> None:
        self.route = route
        self.fail = fail

    def plan(self, utterance: Utterance, tools: list[Mapping[str, Any]]) -> Route:
        if self.fail:
            raise RuntimeError("private planner failure")
        assert self.route is not None
        return self.route


class OrchestratorTests(unittest.TestCase):
    def test_low_confidence_tool_never_executes(self) -> None:
        skill = FakeSkill()
        planner = FixedPlanner(
            Route(
                kind=RouteKind.TOOL,
                confidence=0.2,
                call=ToolCall("test.action"),
                source="test-planner",
            )
        )
        response = Orchestrator(
            DeterministicRouter(), FakeSkills(skill), PolicyEngine(), planner=planner
        ).handle(Utterance.create("unknown request"))
        self.assertEqual(response.route_kind, RouteKind.UNKNOWN)
        self.assertEqual(skill.executions, 0)

    def test_planner_exception_is_translated(self) -> None:
        skill = FakeSkill()
        response = Orchestrator(
            DeterministicRouter(),
            FakeSkills(skill),
            PolicyEngine(),
            planner=FixedPlanner(fail=True),
        ).handle(Utterance.create("unknown request"))
        self.assertEqual(response.route_source, "planner-error")
        self.assertNotIn("private", response.text)

    def test_skill_exception_is_translated(self) -> None:
        skill = FakeSkill(fail=True)
        planner = FixedPlanner(
            Route(
                kind=RouteKind.TOOL,
                confidence=1.0,
                call=ToolCall("test.action"),
                source="test-planner",
            )
        )
        response = Orchestrator(
            DeterministicRouter(), FakeSkills(skill), PolicyEngine(), planner=planner
        ).handle(Utterance.create("unknown request"))
        self.assertFalse(response.result.success)
        self.assertNotIn("private", response.text)

    def test_exact_confirmation_allows_medium_call_once(self) -> None:
        skill = FakeSkill(name="memory.remember", risk=RiskLevel.MEDIUM)
        confirmations = ConfirmationManager()
        orchestrator = Orchestrator(
            DeterministicRouter(),
            FakeSkills(skill),
            PolicyEngine(),
            confirmations=confirmations,
        )
        utterance = Utterance.create("recuerda que mi editor es Helix")
        challenge = orchestrator.handle(utterance)
        self.assertTrue(challenge.requires_confirmation)
        self.assertIsNotNone(challenge.confirmation_token)
        confirmed = orchestrator.handle(
            utterance, confirmation_token=challenge.confirmation_token
        )
        self.assertTrue(confirmed.result.success)
        self.assertEqual(skill.executions, 1)
        reused = orchestrator.handle(
            utterance, confirmation_token=challenge.confirmation_token
        )
        self.assertTrue(reused.requires_confirmation)
        self.assertEqual(skill.executions, 1)

    def test_changed_call_rejects_confirmation_and_issues_fresh_token(self) -> None:
        skill = FakeSkill(name="memory.remember", risk=RiskLevel.MEDIUM)
        orchestrator = Orchestrator(
            DeterministicRouter(),
            FakeSkills(skill),
            PolicyEngine(),
            confirmations=ConfirmationManager(),
        )
        first = orchestrator.handle(
            Utterance.create("recuerda que mi editor es Helix")
        )
        changed = orchestrator.handle(
            Utterance.create("recuerda que mi editor es Vim"),
            confirmation_token=first.confirmation_token,
        )
        self.assertTrue(changed.requires_confirmation)
        self.assertNotEqual(first.confirmation_token, changed.confirmation_token)
        self.assertEqual(skill.executions, 0)

    def test_dry_run_medium_call_needs_no_confirmation(self) -> None:
        skill = FakeSkill(name="memory.remember", risk=RiskLevel.MEDIUM)
        response = Orchestrator(
            DeterministicRouter(),
            FakeSkills(skill),
            PolicyEngine(),
            confirmations=ConfirmationManager(),
        ).handle(
            Utterance.create("recuerda que mi editor es Helix"),
            dry_run=True,
        )
        self.assertFalse(response.requires_confirmation)
        self.assertIsNone(response.confirmation_token)
        self.assertIn("Simulacion", response.text)
        self.assertEqual(skill.executions, 0)


class ModelInvariantTests(unittest.TestCase):
    def test_tool_route_requires_call(self) -> None:
        with self.assertRaises(ValueError):
            Route(kind=RouteKind.TOOL, confidence=1.0)

    def test_tool_call_arguments_are_immutable(self) -> None:
        call = ToolCall("clock.now", {"key": "value"})
        with self.assertRaises(TypeError):
            call.arguments["key"] = "changed"


if __name__ == "__main__":
    unittest.main()
