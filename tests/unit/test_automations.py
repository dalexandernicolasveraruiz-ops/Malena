from __future__ import annotations

import unittest
import tempfile
from pathlib import Path
from typing import Any, Mapping

from malena.adapters.sqlite_memory import SQLiteMemory
from malena.automations.engine import AutomationEngine
from malena.automations.models import AutomationDefinition, AutomationStep
from malena.automations.registry import AutomationRegistry
from malena.core.models import ActionResult, RiskLevel
from malena.core.policy import PolicyEngine
from malena.skills.builtin import build_registry
from malena.skills.registry import SkillRegistry


ROOT = Path(__file__).resolve().parents[2]


class AutomationTests(unittest.TestCase):
    def test_loads_and_matches_example(self) -> None:
        registry = AutomationRegistry.from_directory(ROOT / "automations")
        definition = registry.match("Resumen de la manana")
        self.assertIsNotNone(definition)
        self.assertEqual(definition.id, "morning.status")
        self.assertEqual(len(definition.steps), 2)

    def test_executes_read_only_workflow(self) -> None:
        registry = AutomationRegistry.from_directory(ROOT / "automations")
        definition = registry.get("morning.status")
        self.assertIsNotNone(definition)
        with SQLiteMemory(Path(":memory:")) as memory:
            result = AutomationEngine(build_registry(memory), PolicyEngine()).execute(definition)
        self.assertTrue(result.success)
        self.assertEqual(len(result.steps), 2)

    def test_strict_parser_rejects_string_boolean(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.toml"
            path.write_text(
                """[automation]
id = "invalid.workflow"
version = 1
description = "invalid"
risk = "read_only"
phrases = ["invalid"]

[[steps]]
action = "clock.now"
continue_on_error = "false"
""",
                encoding="utf-8",
            )
            with self.assertRaises(TypeError):
                AutomationRegistry.from_directory(Path(directory))

    def test_rejects_phrase_that_normalizes_to_empty(self) -> None:
        registry = AutomationRegistry()
        invalid = AutomationDefinition(
            id="invalid.phrase",
            version=1,
            description="invalid",
            risk=RiskLevel.READ_ONLY,
            phrases=("!!!",),
            steps=(AutomationStep("clock.now", {}),),
        )
        with self.assertRaisesRegex(ValueError, "vacia despues de normalizar"):
            registry.register(invalid)


class CountingSkill:
    description = "test"
    risk = RiskLevel.READ_ONLY

    def __init__(self, name: str, *, fail: bool = False) -> None:
        self.name = name
        self.fail = fail
        self.executions = 0

    def schema(self) -> Mapping[str, Any]:
        return {"type": "object", "properties": {}, "additionalProperties": False}

    def validate(self, arguments: Mapping[str, Any]) -> Mapping[str, Any]:
        if arguments:
            raise ValueError("no arguments")
        return {}

    def execute(self, arguments: Mapping[str, Any]) -> ActionResult:
        self.executions += 1
        return ActionResult(not self.fail, "failed" if self.fail else "ok")


def definition(*steps: AutomationStep) -> AutomationDefinition:
    return AutomationDefinition(
        id="test.workflow",
        version=1,
        description="test",
        risk=RiskLevel.READ_ONLY,
        phrases=("test workflow",),
        steps=steps,
    )


class AutomationPreflightTests(unittest.TestCase):
    def test_invalid_later_step_prevents_first_execution(self) -> None:
        first = CountingSkill("test.first")
        registry = SkillRegistry()
        registry.register(first)
        workflow = definition(
            AutomationStep("test.first", {}),
            AutomationStep("test.missing", {}),
        )
        result = AutomationEngine(registry, PolicyEngine()).execute(workflow)
        self.assertFalse(result.success)
        self.assertEqual(first.executions, 0)

    def test_preview_never_executes(self) -> None:
        skill = CountingSkill("test.first")
        registry = SkillRegistry()
        registry.register(skill)
        result = AutomationEngine(registry, PolicyEngine()).preview(
            definition(AutomationStep("test.first", {}))
        )
        self.assertTrue(result.success)
        self.assertEqual(skill.executions, 0)

    def test_continued_failure_keeps_workflow_failed(self) -> None:
        failing = CountingSkill("test.fail", fail=True)
        succeeding = CountingSkill("test.succeed")
        registry = SkillRegistry()
        registry.register(failing)
        registry.register(succeeding)
        result = AutomationEngine(registry, PolicyEngine()).execute(
            definition(
                AutomationStep("test.fail", {}, continue_on_error=True),
                AutomationStep("test.succeed", {}),
            )
        )
        self.assertFalse(result.success)
        self.assertEqual(failing.executions, 1)
        self.assertEqual(succeeding.executions, 1)


if __name__ == "__main__":
    unittest.main()
