from __future__ import annotations

import unittest
from typing import Sequence

from malena.core.models import ActionResult
from malena.skills.builtin import ApplicationOpenSkill, RecallSkill, RememberSkill
from malena.skills.registry import SkillRegistry


class FakeMemory:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def remember(self, key: str, value: str, *, source: str) -> None:
        self.values[key] = value

    def recall(self, key: str) -> str | None:
        return self.values.get(key)

    def search(self, query: str, *, limit: int = 10) -> list[tuple[str, str]]:
        return []

    def list_all(self) -> list[tuple[str, str]]:
        return list(self.values.items())


class FakeRunner:
    def __init__(self) -> None:
        self.argv: tuple[str, ...] | None = None

    def run(self, argv: Sequence[str], *, timeout: float) -> ActionResult:
        self.argv = tuple(argv)
        return ActionResult(True, "ok")


class SkillTests(unittest.TestCase):
    def test_registry_rejects_duplicate_name(self) -> None:
        memory = FakeMemory()
        registry = SkillRegistry()
        registry.register(RememberSkill(memory))
        with self.assertRaises(ValueError):
            registry.register(RememberSkill(memory))

    def test_memory_requires_explicit_key_and_value(self) -> None:
        skill = RememberSkill(FakeMemory())
        with self.assertRaises(ValueError):
            skill.validate({"key": "", "value": "x"})

    def test_memory_rejects_extra_fields_and_non_strings(self) -> None:
        skill = RememberSkill(FakeMemory())
        with self.assertRaises(ValueError):
            skill.validate({"key": "editor", "value": "Helix", "extra": True})
        with self.assertRaises(TypeError):
            skill.validate({"key": "editor", "value": None})

    def test_persistent_memory_is_medium_risk(self) -> None:
        self.assertEqual(RememberSkill(FakeMemory()).risk.value, "medium")

    def test_memory_canonicalizes_compatibility_characters_before_confirmation(self) -> None:
        skill = RememberSkill(FakeMemory())
        arguments = skill.validate({"key": "ｅditor", "value": "① Bogotá"})
        self.assertEqual(arguments, {"key": "editor", "value": "1 Bogotá"})

    def test_memory_round_trip(self) -> None:
        memory = FakeMemory()
        remember = RememberSkill(memory)
        recall = RecallSkill(memory)
        remember.execute(remember.validate({"key": "editor", "value": "Helix"}))
        result = recall.execute(recall.validate({"key": "editor"}))
        self.assertTrue(result.success)
        self.assertIn("Helix", result.message)

    def test_application_uses_allowlisted_argv(self) -> None:
        runner = FakeRunner()
        skill = ApplicationOpenSkill(runner, "/usr/bin/omarchy")
        result = skill.execute(skill.validate({"app": "terminal"}))
        self.assertTrue(result.success)
        self.assertEqual(runner.argv, ("/usr/bin/omarchy", "launch", "terminal"))

    def test_application_rejects_unknown_name(self) -> None:
        skill = ApplicationOpenSkill(FakeRunner(), "/usr/bin/omarchy")
        with self.assertRaises(ValueError):
            skill.validate({"app": "rm -rf"})

    def test_application_validation_does_not_require_installed_command(self) -> None:
        skill = ApplicationOpenSkill(FakeRunner(), None)
        arguments = skill.validate({"app": "terminal"})
        self.assertFalse(skill.execute(arguments).success)

    def test_no_argument_skill_rejects_non_mapping(self) -> None:
        from malena.skills.builtin import ClockSkill

        with self.assertRaises(TypeError):
            ClockSkill().validate([])


if __name__ == "__main__":
    unittest.main()
