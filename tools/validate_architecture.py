#!/usr/bin/env python3
from __future__ import annotations

import ast
import os
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Mapping


ROOT = Path(__file__).resolve().parents[1]
EXPECTED_AREAS = {
    "core",
    "skills",
    "adapters",
    "automations",
    "learning",
    "integration",
    "governance",
}
TASK_ID = re.compile(r"^TASK-[0-9]{3,}$")
TASK_FIELDS = {
    "id",
    "title",
    "status",
    "area",
    "depends_on",
    "goal",
    "allowed_paths",
    "acceptance",
}
TASK_STATUSES = {"ready", "blocked", "completed"}
REQUIRED = (
    "AGENTS.md",
    "CONTRIBUTING.md",
    "PROJECT_STATUS.md",
    "README.md",
    "docs/ARCHITECTURE.md",
    "docs/AGENT_WORKFLOW.md",
    "docs/ROADMAP.md",
    "docs/SECURITY.md",
    "docs/TRAINING.md",
    "docs/contracts/CORE.md",
    "docs/contracts/SKILLS.md",
    "docs/contracts/MODELS.md",
    "docs/contracts/STORAGE.md",
    "docs/contracts/AUTOMATIONS.md",
    "docs/contracts/VOICE.md",
    ".agents/ownership.toml",
    ".agents/templates/handoff.md",
    ".agents/templates/task.toml",
    "bin/agent",
    "bin/check",
    "tools/agent_coordination.py",
    "tools/validate_architecture.py",
)
EXECUTABLES = (
    "bin/agent",
    "bin/check",
    "bin/malena",
    "tools/agent_coordination.py",
    "tools/validate_architecture.py",
)


@dataclass(frozen=True, slots=True)
class Area:
    name: str
    paths: tuple[str, ...]
    depends_on: tuple[str, ...]


def main() -> int:
    errors: list[str] = []
    errors.extend(validate_required_files())
    areas, ownership_errors = validate_ownership()
    errors.extend(ownership_errors)
    errors.extend(validate_python(areas=areas))
    errors.extend(validate_tasks(areas=areas))
    errors.extend(validate_automations())
    if errors:
        for error in errors:
            print(f"ARCHITECTURE ERROR: {error}", file=sys.stderr)
        return 1
    print("Architecture validation passed.")
    return 0


def validate_required_files(root: Path | None = None) -> list[str]:
    root = root or ROOT
    errors = [f"missing required file: {path}" for path in REQUIRED if not (root / path).is_file()]
    for relative in EXECUTABLES:
        path = root / relative
        if path.exists() and not os.access(path, os.X_OK):
            errors.append(f"required executable has no execute bit: {relative}")
    return errors


def normalize_path(raw: Any, *, context: str) -> tuple[str | None, str | None]:
    if not isinstance(raw, str) or not raw or raw != raw.strip() or "\\" in raw:
        return None, f"invalid {context} path: {raw!r}"
    path = PurePosixPath(raw)
    normalized = path.as_posix().strip("/")
    if path.is_absolute() or ".." in path.parts or normalized in {"", "."}:
        return None, f"unsafe {context} path: {raw!r}"
    if normalized != raw.rstrip("/"):
        return None, f"non-canonical {context} path: {raw!r}"
    return normalized, None


def scopes_overlap(left: str, right: str) -> bool:
    left_parts = PurePosixPath(left).parts
    right_parts = PurePosixPath(right).parts
    shorter = min(len(left_parts), len(right_parts))
    return left_parts[:shorter] == right_parts[:shorter]


def path_in_scope(path: str, scope: str) -> bool:
    return path == scope or path.startswith(f"{scope}/")


def parse_ownership(payload: Mapping[str, Any]) -> tuple[dict[str, Area], list[str]]:
    errors: list[str] = []
    if set(payload) != {"architecture_version", "areas"}:
        errors.append("ownership root must contain only architecture_version and areas")
    if payload.get("architecture_version") != 1:
        errors.append("ownership architecture_version must be 1")
    raw_areas = payload.get("areas")
    if not isinstance(raw_areas, list):
        return {}, [*errors, "ownership areas must be an array"]

    areas: dict[str, Area] = {}
    all_boundaries: list[tuple[str, str]] = []
    for index, raw_area in enumerate(raw_areas):
        if not isinstance(raw_area, dict):
            errors.append(f"ownership area {index} must be a table")
            continue
        if set(raw_area) != {"name", "paths", "depends_on"}:
            errors.append(f"ownership area {index} has missing or unknown fields")
        name = raw_area.get("name")
        if not isinstance(name, str) or name not in EXPECTED_AREAS:
            errors.append(f"invalid ownership area name: {name!r}")
            continue
        if name in areas:
            errors.append(f"duplicate ownership area: {name}")
            continue
        raw_paths = raw_area.get("paths")
        raw_dependencies = raw_area.get("depends_on")
        if not isinstance(raw_paths, list) or not raw_paths:
            errors.append(f"ownership area {name} needs paths")
            raw_paths = []
        if not isinstance(raw_dependencies, list) or not all(
            isinstance(item, str) for item in raw_dependencies
        ):
            errors.append(f"ownership area {name} has invalid depends_on")
            raw_dependencies = []
        paths: list[str] = []
        for raw_path in raw_paths:
            normalized, error = normalize_path(raw_path, context="ownership")
            if error:
                errors.append(error)
            elif normalized is not None:
                paths.append(normalized)
                all_boundaries.append((name, normalized))
        if len(paths) != len(set(paths)):
            errors.append(f"ownership area {name} has duplicate paths")
        if name in raw_dependencies:
            errors.append(f"ownership area {name} depends on itself")
        areas[name] = Area(name, tuple(paths), tuple(raw_dependencies))

    missing = EXPECTED_AREAS - areas.keys()
    extra = areas.keys() - EXPECTED_AREAS
    if missing:
        errors.append(f"missing ownership areas: {sorted(missing)}")
    if extra:
        errors.append(f"unknown ownership areas: {sorted(extra)}")
    for area in areas.values():
        unknown = set(area.depends_on) - areas.keys()
        if unknown:
            errors.append(f"ownership area {area.name} has unknown dependencies: {sorted(unknown)}")
    for index, (left_owner, left) in enumerate(all_boundaries):
        for right_owner, right in all_boundaries[index + 1 :]:
            if scopes_overlap(left, right):
                errors.append(
                    f"ownership overlap: {left_owner}:{left} and {right_owner}:{right}"
                )
    errors.extend(graph_cycle_errors({name: area.depends_on for name, area in areas.items()}, "area"))
    return areas, errors


def validate_ownership(root: Path | None = None) -> tuple[dict[str, Area], list[str]]:
    root = root or ROOT
    path = root / ".agents/ownership.toml"
    if not path.is_file():
        return {}, ["missing ownership map"]
    try:
        with path.open("rb") as stream:
            payload = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError) as error:
        return {}, [f"invalid ownership map: {error}"]
    areas, errors = parse_ownership(payload)
    if areas:
        for relative in governed_files(root):
            owners = owners_for(relative, areas)
            if not owners:
                errors.append(f"unowned repository file: {relative}")
            elif len(owners) > 1:
                errors.append(f"multiply owned repository file: {relative} ({', '.join(owners)})")
    return areas, errors


def governed_files(root: Path) -> tuple[str, ...]:
    excluded_directories = {
        ".git",
        ".venv",
        ".pytest_cache",
        "__pycache__",
        "artifacts",
        "build",
        "checkpoints",
        "data",
        "dist",
    }
    excluded_prefixes = (
        ".agents/claims/",
        ".agents/history/",
    )
    excluded_files = {".agents/coordination.lock", ".agents/events.jsonl"}
    files: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file() and not path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix()
        if any(part in excluded_directories for part in PurePosixPath(relative).parts):
            continue
        if relative in excluded_files or relative.startswith(excluded_prefixes):
            continue
        if relative.endswith((".pyc", ".pyo")) or ".egg-info/" in relative:
            continue
        files.append(relative)
    return tuple(sorted(files))


def owners_for(path: str, areas: Mapping[str, Area]) -> list[str]:
    return [
        area.name
        for area in areas.values()
        if any(path_in_scope(path, boundary) for boundary in area.paths)
    ]


def graph_cycle_errors(graph: Mapping[str, tuple[str, ...]], label: str) -> list[str]:
    errors: list[str] = []
    visiting: list[str] = []
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            cycle = visiting[visiting.index(node) :] + [node]
            message = f"{label} dependency cycle: {' -> '.join(cycle)}"
            if message not in errors:
                errors.append(message)
            return
        if node in visited:
            return
        visiting.append(node)
        for dependency in graph.get(node, ()):
            if dependency in graph:
                visit(dependency)
        visiting.pop()
        visited.add(node)

    for name in graph:
        visit(name)
    return errors


def validate_tasks(
    root: Path | None = None, *, areas: Mapping[str, Area] | None = None
) -> list[str]:
    root = root or ROOT
    if areas is None:
        areas, ownership_errors = validate_ownership(root)
        if ownership_errors:
            return ["task ownership cannot be checked until ownership is valid"]
    tasks: dict[str, tuple[dict[str, Any], Path]] = {}
    errors: list[str] = []
    for path in sorted((root / ".agents/tasks").glob("*.toml")):
        try:
            with path.open("rb") as stream:
                payload = tomllib.load(stream)
        except (OSError, tomllib.TOMLDecodeError) as error:
            errors.append(f"invalid task {path.name}: {error}")
            continue
        task_id = payload.get("id")
        if not isinstance(task_id, str) or not TASK_ID.fullmatch(task_id):
            errors.append(f"invalid task id in {path.name}: {task_id!r}")
            continue
        if task_id in tasks:
            errors.append(f"duplicate task id: {task_id}")
            continue
        if not (path.name == f"{task_id}.toml" or path.name.startswith(f"{task_id}-")):
            errors.append(f"task filename does not match id {task_id}: {path.name}")
        tasks[task_id] = (payload, path)

    if not tasks:
        return [*errors, "task directory is empty"]
    graph: dict[str, tuple[str, ...]] = {}
    for task_id, (payload, path) in tasks.items():
        unknown_fields = set(payload) - TASK_FIELDS
        missing_fields = TASK_FIELDS - set(payload)
        if unknown_fields:
            errors.append(f"task {task_id} has unknown fields: {sorted(unknown_fields)}")
        if missing_fields:
            errors.append(f"task {task_id} misses fields: {sorted(missing_fields)}")
        for field in ("title", "goal"):
            if not isinstance(payload.get(field), str) or not payload.get(field, "").strip():
                errors.append(f"task {task_id} has invalid {field}")
        status = payload.get("status")
        if status not in TASK_STATUSES:
            errors.append(f"task {task_id} has invalid status: {status!r}")
        area = payload.get("area")
        if area not in areas:
            errors.append(f"task {task_id} has unknown area: {area!r}")
        dependencies = payload.get("depends_on")
        if not isinstance(dependencies, list) or not all(
            isinstance(item, str) for item in dependencies
        ):
            errors.append(f"task {task_id} has invalid depends_on")
            dependencies = []
        if len(dependencies) != len(set(dependencies)) or task_id in dependencies:
            errors.append(f"task {task_id} has duplicate or self dependency")
        graph[task_id] = tuple(dependencies)

        acceptance = payload.get("acceptance")
        if not isinstance(acceptance, list) or not acceptance or not all(
            isinstance(item, str) and item.strip() for item in acceptance
        ):
            errors.append(f"task {task_id} has invalid acceptance criteria")
        raw_paths = payload.get("allowed_paths")
        if not isinstance(raw_paths, list) or not raw_paths:
            errors.append(f"task {task_id} has invalid allowed_paths")
            raw_paths = []
        normalized_paths: list[str] = []
        for raw_path in raw_paths:
            normalized, error = normalize_path(raw_path, context=f"task {task_id}")
            if error:
                errors.append(error)
                continue
            assert normalized is not None
            normalized_paths.append(normalized)
            owners = owners_for(normalized, areas)
            if owners != [area]:
                errors.append(
                    f"task {task_id} path {normalized} belongs to {owners or ['no area']}, "
                    f"not {area}"
                )
        for index, left in enumerate(normalized_paths):
            for right in normalized_paths[index + 1 :]:
                if scopes_overlap(left, right):
                    errors.append(f"task {task_id} has redundant paths: {left} and {right}")

    for task_id, dependencies in graph.items():
        unknown = set(dependencies) - tasks.keys()
        if unknown:
            errors.append(f"task {task_id} has unknown dependencies: {sorted(unknown)}")
        status = tasks[task_id][0].get("status")
        incomplete = [
            dependency
            for dependency in dependencies
            if dependency in tasks and tasks[dependency][0].get("status") != "completed"
        ]
        if status in {"ready", "completed"} and incomplete:
            errors.append(
                f"task {task_id} is {status} with incomplete dependencies: {incomplete}"
            )
        if status == "blocked" and not incomplete:
            errors.append(f"task {task_id} is blocked without an incomplete dependency")
    errors.extend(graph_cycle_errors(graph, "task"))
    return errors


def validate_python(
    root: Path | None = None, *, areas: Mapping[str, Area] | None = None
) -> list[str]:
    root = root or ROOT
    if areas is None:
        areas, ownership_errors = validate_ownership(root)
        if ownership_errors:
            return ["Python dependencies cannot be checked until ownership is valid"]
    errors: list[str] = []
    paths = [*(root / "src").rglob("*.py"), *(root / "tools").rglob("*.py")]
    for path in sorted(paths):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as error:
            errors.append(f"syntax error in {path.relative_to(root)}: {error}")
            continue
        relative = path.relative_to(root).as_posix()
        source_owners = owners_for(relative, areas)
        source_area = source_owners[0] if len(source_owners) == 1 else None
        subprocess_modules, subprocess_functions = subprocess_aliases(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for keyword in node.keywords:
                    if (
                        keyword.arg == "shell"
                        and isinstance(keyword.value, ast.Constant)
                        and keyword.value.value is True
                    ):
                        errors.append(f"shell=True is forbidden: {relative}:{node.lineno}")
                if relative.startswith("src/") and is_subprocess_call(
                    node, subprocess_modules, subprocess_functions
                ):
                    if source_area not in {"adapters", "skills"}:
                        errors.append(
                            f"runtime subprocess outside adapters or skills: {relative}:{node.lineno}"
                        )
                    keywords = {keyword.arg: keyword.value for keyword in node.keywords}
                    shell = keywords.get("shell")
                    if not isinstance(shell, ast.Constant) or shell.value is not False:
                        errors.append(
                            f"runtime subprocess must set shell=False: {relative}:{node.lineno}"
                        )
                    if "timeout" not in keywords:
                        errors.append(
                            f"runtime subprocess needs timeout: {relative}:{node.lineno}"
                        )
            if source_area is not None and relative.startswith("src/"):
                for module in imported_modules(node, relative):
                    target_area = module_area(module)
                    if (
                        target_area is not None
                        and target_area != source_area
                        and target_area not in areas[source_area].depends_on
                    ):
                        errors.append(
                            f"undeclared {source_area}->{target_area} import in "
                            f"{relative}:{getattr(node, 'lineno', '?')}"
                        )
    return errors


def imported_modules(node: ast.AST, relative: str) -> tuple[str, ...]:
    if isinstance(node, ast.ImportFrom) and node.module:
        module = resolve_import_module(node, relative)
        expanded = [module] if module else []
        if module == "malena":
            expanded.extend(f"malena.{alias.name}" for alias in node.names)
        return tuple(expanded)
    if isinstance(node, ast.ImportFrom) and node.level:
        module = resolve_import_module(node, relative)
        if module is None:
            return ()
        expanded = [module]
        if module == "malena":
            expanded.extend(f"malena.{alias.name}" for alias in node.names)
        return tuple(expanded)
    if isinstance(node, ast.Import):
        return tuple(alias.name for alias in node.names)
    return ()


def resolve_import_module(node: ast.ImportFrom, relative: str) -> str | None:
    if node.level == 0:
        return node.module
    path = PurePosixPath(relative)
    if len(path.parts) < 3 or path.parts[0] != "src":
        return node.module
    module_parts = list(path.parts[1:])
    if module_parts[-1] == "__init__.py":
        module_parts = module_parts[:-1]
    else:
        module_parts = module_parts[:-1]
    keep = len(module_parts) - (node.level - 1)
    if keep < 1:
        return None
    resolved = module_parts[:keep]
    if node.module:
        resolved.extend(node.module.split("."))
    return ".".join(resolved)


def module_area(module: str) -> str | None:
    mapping = {
        "malena.core": "core",
        "malena.skills": "skills",
        "malena.adapters": "adapters",
        "malena.automations": "automations",
        "malena.learning": "learning",
        "malena.cli": "integration",
        "malena.config": "integration",
    }
    for prefix, area in mapping.items():
        if module == prefix or module.startswith(f"{prefix}."):
            return area
    return None


def subprocess_aliases(tree: ast.AST) -> tuple[set[str], set[str]]:
    modules = {"subprocess"}
    functions: set[str] = set()
    call_names = {"call", "check_call", "check_output", "Popen", "run"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "subprocess":
                    modules.add(alias.asname or alias.name)
        if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module == "subprocess":
            for alias in node.names:
                if alias.name in call_names:
                    functions.add(alias.asname or alias.name)
    return modules, functions


def is_subprocess_call(
    node: ast.Call, module_aliases: set[str], function_aliases: set[str]
) -> bool:
    function = node.func
    attribute_call = (
        isinstance(function, ast.Attribute)
        and isinstance(function.value, ast.Name)
        and function.value.id in module_aliases
        and function.attr in {"call", "check_call", "check_output", "Popen", "run"}
    )
    return attribute_call or (
        isinstance(function, ast.Name) and function.id in function_aliases
    )


def validate_automations(root: Path | None = None) -> list[str]:
    root = root or ROOT
    errors: list[str] = []
    for path in sorted((root / "automations").glob("*.toml")):
        try:
            with path.open("rb") as stream:
                payload = tomllib.load(stream)
        except (OSError, tomllib.TOMLDecodeError) as error:
            errors.append(f"invalid automation {path.name}: {error}")
            continue
        if set(payload) != {"automation", "steps"}:
            errors.append(f"automation {path.name} has unknown or missing root fields")
        meta = payload.get("automation")
        steps = payload.get("steps")
        if not isinstance(meta, dict) or set(meta) != {
            "id",
            "version",
            "description",
            "risk",
            "phrases",
        }:
            errors.append(f"automation {path.name} has invalid [automation] fields")
        if not isinstance(steps, list):
            errors.append(f"automation {path.name} steps must be an array")
            continue
        for index, step in enumerate(steps):
            if not isinstance(step, dict) or not {"action"} <= set(step) <= {
                "action",
                "arguments",
                "continue_on_error",
            }:
                errors.append(f"automation {path.name} step {index} has invalid fields")
                continue
            if not isinstance(step.get("action"), str) or not isinstance(
                step.get("arguments", {}), dict
            ):
                errors.append(f"automation {path.name} step {index} has invalid types")
            if "continue_on_error" in step and type(step["continue_on_error"]) is not bool:
                errors.append(f"automation {path.name} step {index} has non-boolean continue_on_error")

    sys.path.insert(0, str(root / "src"))
    try:
        from malena.automations.registry import AutomationRegistry
        from malena.skills.builtin import build_registry

        automation_registry = AutomationRegistry.from_directory(root / "automations")
        skill_registry = build_registry(object())
        risk_order = {"read_only": 0, "low": 1, "medium": 2, "high": 3}
        for definition in automation_registry.list_all():
            for step in definition.steps:
                skill = skill_registry.get(step.action)
                if skill is None:
                    errors.append(f"automation {definition.id} uses unknown skill {step.action}")
                    continue
                if risk_order[definition.risk.value] < risk_order[skill.risk.value]:
                    errors.append(
                        f"automation {definition.id} understates risk for skill {step.action}"
                    )
                try:
                    skill.validate(step.arguments)
                except (TypeError, ValueError) as error:
                    errors.append(f"automation {definition.id} has invalid step {step.action}: {error}")
    except (KeyError, TypeError, ValueError) as error:
        errors.append(f"automation validation failed: {error}")
    finally:
        sys.path.pop(0)
    return errors


if __name__ == "__main__":
    raise SystemExit(main())
