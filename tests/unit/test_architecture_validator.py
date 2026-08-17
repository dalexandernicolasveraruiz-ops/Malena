from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools import validate_architecture as validator


ROOT = Path(__file__).resolve().parents[2]


def ownership_payload() -> dict[str, object]:
    areas = []
    for name in sorted(validator.EXPECTED_AREAS):
        areas.append(
            {
                "name": name,
                "paths": [f"owned/{name}"],
                "depends_on": [],
            }
        )
    return {"architecture_version": 1, "areas": areas}


class RepositoryValidationTests(unittest.TestCase):
    def test_repository_ownership_and_tasks_are_valid(self) -> None:
        areas, errors = validator.validate_ownership(ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(validator.validate_tasks(ROOT, areas=areas), [])

    def test_repository_automations_are_valid(self) -> None:
        self.assertEqual(validator.validate_automations(ROOT), [])

    def test_repository_python_dependencies_are_valid(self) -> None:
        areas, errors = validator.validate_ownership(ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(validator.validate_python(ROOT, areas=areas), [])


class OwnershipValidationTests(unittest.TestCase):
    def test_rejects_overlapping_boundaries(self) -> None:
        payload = ownership_payload()
        payload["areas"][0]["paths"] = ["src/malena"]
        payload["areas"][1]["paths"] = ["src/malena/core"]
        _, errors = validator.parse_ownership(payload)
        self.assertTrue(any("ownership overlap" in error for error in errors))

    def test_rejects_dependency_cycle(self) -> None:
        payload = ownership_payload()
        by_name = {area["name"]: area for area in payload["areas"]}
        by_name["core"]["depends_on"] = ["skills"]
        by_name["skills"]["depends_on"] = ["core"]
        _, errors = validator.parse_ownership(payload)
        self.assertTrue(any("dependency cycle" in error for error in errors))

    def test_rejects_unknown_fields(self) -> None:
        payload = ownership_payload()
        payload["unexpected"] = True
        _, errors = validator.parse_ownership(payload)
        self.assertTrue(any("ownership root" in error for error in errors))


class TaskValidationTests(unittest.TestCase):
    def test_rejects_path_owned_by_another_area(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tasks = root / ".agents/tasks"
            tasks.mkdir(parents=True)
            (tasks / "TASK-100-test.toml").write_text(
                """id = "TASK-100"
title = "Bad owner"
status = "ready"
area = "core"
depends_on = []
goal = "Exercise ownership"
allowed_paths = ["src/malena/skills"]
acceptance = ["Rejected"]
""",
                encoding="utf-8",
            )
            areas = {
                "core": validator.Area("core", ("src/malena/core",), ()),
                "skills": validator.Area("skills", ("src/malena/skills",), ("core",)),
            }
            errors = validator.validate_tasks(root, areas=areas)
            self.assertTrue(any("not core" in error for error in errors))

    def test_rejects_blocked_task_when_dependencies_are_complete(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tasks = root / ".agents/tasks"
            tasks.mkdir(parents=True)
            common = """title = "Task"
area = "core"
goal = "Exercise states"
allowed_paths = ["src/malena/core"]
acceptance = ["Checked"]
"""
            (tasks / "TASK-100-first.toml").write_text(
                'id = "TASK-100"\nstatus = "completed"\ndepends_on = []\n' + common,
                encoding="utf-8",
            )
            (tasks / "TASK-101-second.toml").write_text(
                'id = "TASK-101"\nstatus = "blocked"\ndepends_on = ["TASK-100"]\n'
                + common,
                encoding="utf-8",
            )
            areas = {"core": validator.Area("core", ("src/malena/core",), ())}
            errors = validator.validate_tasks(root, areas=areas)
            self.assertTrue(any("blocked without" in error for error in errors))

    def test_rejects_completed_task_with_incomplete_dependency(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tasks = root / ".agents/tasks"
            tasks.mkdir(parents=True)
            common = """title = "Task"
area = "core"
goal = "Exercise states"
allowed_paths = ["src/malena/core"]
acceptance = ["Checked"]
"""
            (tasks / "TASK-100-first.toml").write_text(
                'id = "TASK-100"\nstatus = "ready"\ndepends_on = []\n' + common,
                encoding="utf-8",
            )
            (tasks / "TASK-101-second.toml").write_text(
                'id = "TASK-101"\nstatus = "completed"\ndepends_on = ["TASK-100"]\n'
                + common,
                encoding="utf-8",
            )
            areas = {"core": validator.Area("core", ("src/malena/core",), ())}
            errors = validator.validate_tasks(root, areas=areas)
            self.assertTrue(any("completed with incomplete" in error for error in errors))


class PythonBoundaryTests(unittest.TestCase):
    def test_rejects_core_import_of_skills(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "src/malena/core"
            source.mkdir(parents=True)
            (source / "bad.py").write_text(
                "from malena.skills.registry import SkillRegistry\n", encoding="utf-8"
            )
            areas = {
                "core": validator.Area("core", ("src/malena/core",), ()),
                "skills": validator.Area("skills", ("src/malena/skills",), ("core",)),
            }
            errors = validator.validate_python(root, areas=areas)
            self.assertTrue(any("undeclared core->skills" in error for error in errors))

    def test_rejects_relative_and_from_package_core_imports(self) -> None:
        for statement in (
            "from ..skills import registry\n",
            "from .. import skills\n",
            "from malena import skills\n",
        ):
            with self.subTest(statement=statement), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = root / "src/malena/core"
                source.mkdir(parents=True)
                (source / "bad.py").write_text(statement, encoding="utf-8")
                areas = {
                    "core": validator.Area("core", ("src/malena/core",), ()),
                    "skills": validator.Area(
                        "skills", ("src/malena/skills",), ("core",)
                    ),
                }
                errors = validator.validate_python(root, areas=areas)
                self.assertTrue(any("undeclared core->skills" in error for error in errors))

    def test_runtime_subprocess_requires_explicit_safety_arguments(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "src/malena/skills"
            source.mkdir(parents=True)
            (source / "bad.py").write_text(
                "import subprocess\nsubprocess.run(['fixed'])\n", encoding="utf-8"
            )
            areas = {"skills": validator.Area("skills", ("src/malena/skills",), ())}
            errors = validator.validate_python(root, areas=areas)
            self.assertTrue(any("shell=False" in error for error in errors))
            self.assertTrue(any("needs timeout" in error for error in errors))

    def test_aliased_subprocess_is_also_checked(self) -> None:
        for source_text in (
            "import subprocess as sp\nsp.run(['unsafe'])\n",
            "from subprocess import run as execute\nexecute(['unsafe'])\n",
        ):
            with self.subTest(source=source_text), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source = root / "src/malena/skills"
                source.mkdir(parents=True)
                (source / "bad.py").write_text(source_text, encoding="utf-8")
                areas = {
                    "skills": validator.Area("skills", ("src/malena/skills",), ())
                }
                errors = validator.validate_python(root, areas=areas)
                self.assertTrue(any("shell=False" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
