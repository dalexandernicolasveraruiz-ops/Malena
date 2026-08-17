#!/usr/bin/env python3
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import tomllib
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, Iterator
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
AGENT_DIR = ROOT / ".agents"
TASKS_DIR = AGENT_DIR / "tasks"
HANDOFFS_DIR = AGENT_DIR / "handoffs"
IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")


def coordination_directory(root: Path) -> Path:
    completed = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    if completed.returncode != 0:
        return root / ".agents"
    common = Path(completed.stdout.strip())
    if not common.is_absolute():
        common = (root / common).resolve()
    return common / "malena-coordination"


COORDINATION_DIR = coordination_directory(ROOT)
CLAIMS_DIR = COORDINATION_DIR / "claims"
HISTORY_DIR = COORDINATION_DIR / "history"
COMPLETIONS_DIR = COORDINATION_DIR / "completions"
LOCK_PATH = COORDINATION_DIR / "coordination.lock"


def now() -> str:
    return datetime.now(UTC).isoformat()


@contextmanager
def coordination_lock() -> Iterator[None]:
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(LOCK_PATH, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def validate_identifier(value: str, kind: str) -> str:
    if not IDENTIFIER.fullmatch(value) or "--" in value:
        raise ValueError(f"Invalid {kind}: {value!r}")
    return value


def normalize_scope(raw: str) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Scope cannot be empty")
    path = PurePosixPath(raw)
    if path.is_absolute() or ".." in path.parts:
        raise ValueError(f"Scope must be repository-relative: {raw}")
    normalized = path.as_posix().strip("/")
    if normalized in {"", "."}:
        raise ValueError("Repository-wide scope is not allowed")
    return normalized


def scopes_overlap(left: str, right: str) -> bool:
    left_parts = PurePosixPath(left).parts
    right_parts = PurePosixPath(right).parts
    shorter = min(len(left_parts), len(right_parts))
    return left_parts[:shorter] == right_parts[:shorter]


def path_in_scope(path: str, scope: str) -> bool:
    return path == scope or path.startswith(f"{scope}/")


def claim_path(task: str, agent: str) -> Path:
    return CLAIMS_DIR / f"{task}--{agent}.json"


def handoff_path(task: str, agent: str) -> str:
    return f".agents/handoffs/{task}--{agent}.md"


def completion_path(task: str) -> Path:
    return COMPLETIONS_DIR / f"{task}.json"


def load_claims() -> list[dict[str, Any]]:
    claims: list[dict[str, Any]] = []
    for path in sorted(CLAIMS_DIR.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as error:
            raise ValueError(f"Corrupt claim {path.name}: {error}") from error
        if not isinstance(payload, dict):
            raise ValueError(f"Corrupt claim {path.name}: root must be an object")
        payload["_path"] = path
        claims.append(payload)
    return claims


def load_tasks() -> dict[str, tuple[dict[str, Any], Path]]:
    tasks: dict[str, tuple[dict[str, Any], Path]] = {}
    for path in sorted(TASKS_DIR.glob("*.toml")):
        try:
            with path.open("rb") as stream:
                payload = tomllib.load(stream)
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise ValueError(f"Invalid task file {path.name}: {error}") from error
        task_id = payload.get("id")
        if not isinstance(task_id, str):
            raise ValueError(f"Task {path.name} has no string id")
        validate_identifier(task_id, "task id")
        if task_id in tasks:
            raise ValueError(f"Duplicate task id: {task_id}")
        tasks[task_id] = (payload, path)
    return tasks


def task_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_task_for_claim(task: str, scopes: list[str]) -> tuple[dict[str, Any], Path]:
    tasks = load_tasks()
    if task not in tasks:
        raise ValueError(f"Unknown task: {task}")
    payload, path = tasks[task]
    if payload.get("status") != "ready":
        raise ValueError(f"Task {task} is not ready (status={payload.get('status')!r})")
    dependencies = payload.get("depends_on", [])
    if not isinstance(dependencies, list) or not all(isinstance(item, str) for item in dependencies):
        raise ValueError(f"Task {task} has invalid depends_on")
    for dependency in dependencies:
        if dependency not in tasks:
            raise ValueError(f"Task {task} has unknown dependency {dependency}")
        dependency_status = tasks[dependency][0].get("status")
        if dependency_status != "completed" and not completion_path(dependency).is_file():
            raise ValueError(
                f"Task {task} dependency {dependency} is not complete "
                f"(status={dependency_status!r})"
            )
    allowed = payload.get("allowed_paths")
    if not isinstance(allowed, list) or not allowed or not all(isinstance(item, str) for item in allowed):
        raise ValueError(f"Task {task} has invalid allowed_paths")
    normalized_allowed = [normalize_scope(item) for item in allowed]
    for scope in scopes:
        if not any(path_in_scope(scope, boundary) for boundary in normalized_allowed):
            raise ValueError(f"Scope {scope} is outside task {task} allowed_paths")
    return payload, path


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    encoded = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    write_bytes_atomic(path, encoded, mode=0o600)


def write_bytes_atomic(path: Path, content: bytes, *, mode: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp-{os.getpid()}-{uuid4().hex}")
    descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, mode)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        fsync_directory(path.parent)
    finally:
        if temporary.exists():
            temporary.unlink()


def fsync_directory(path: Path) -> None:
    directory = os.open(path, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def command_claim(args: argparse.Namespace) -> int:
    task = validate_identifier(args.task, "task id")
    agent = validate_identifier(args.agent, "agent id")
    scopes = sorted(set(normalize_scope(item) for item in args.scope))
    if not scopes:
        raise ValueError("At least one --scope is required")
    for index, left in enumerate(scopes):
        for right in scopes[index + 1 :]:
            if scopes_overlap(left, right):
                raise ValueError(f"Redundant scopes in one claim: {left} and {right}")
    _, task_path = validate_task_for_claim(task, scopes)

    bootstrap = bool(getattr(args, "bootstrap", False))
    if not git_has_head() and not bootstrap:
        raise ValueError("Repository has no baseline HEAD; only an integrator may use --bootstrap")
    base_commit = git_head() if git_has_head() else None
    if base_commit is not None:
        dirty = sorted(
            path
            for path in git_changed_files(base_commit)
            if any(path_in_scope(path, scope) for scope in scopes)
        )
        if dirty:
            raise ValueError("Cannot claim a dirty scope: " + ", ".join(dirty))

    derived_handoff = handoff_path(task, agent)
    claimed_scopes = sorted([*scopes, derived_handoff])
    with coordination_lock():
        destination = claim_path(task, agent)
        if completion_path(task).exists():
            raise ValueError(f"Task {task} already has a shared completion marker")
        if destination.exists():
            raise ValueError(f"Claim already exists: {destination.name}")
        existing_claims = load_claims()
        structural_errors = validate_claims(existing_claims)
        if structural_errors:
            raise ValueError("Existing coordination state is invalid:\n  " + "\n  ".join(structural_errors))
        for existing in existing_claims:
            if existing.get("agent") == agent:
                raise ValueError(f"Agent {agent} already has an active claim")
            if existing.get("worktree") == str(ROOT.resolve()):
                raise ValueError(f"Worktree {ROOT.resolve()} already has an active claim")
            for requested_scope in claimed_scopes:
                for existing_scope in existing.get("scopes", []):
                    if scopes_overlap(requested_scope, str(existing_scope)):
                        raise ValueError(
                            f"Scope conflict: {requested_scope} conflicts with {existing_scope} "
                            f"owned by {existing.get('agent')} ({existing.get('task')})"
                        )
        timestamp = now()
        write_json_atomic(
            destination,
            {
                "version": 2,
                "task": task,
                "agent": agent,
                "scopes": claimed_scopes,
                "status": "active",
                "created_at": timestamp,
                "updated_at": timestamp,
                "base_commit": base_commit,
                "worktree": str(ROOT.resolve()),
                "task_digest": task_digest(task_path),
                "handoff": derived_handoff,
                "bootstrap": bootstrap,
            },
        )
    print(f"Claimed {task} for {agent}: {', '.join(claimed_scopes)}")
    if bootstrap:
        print("WARNING: bootstrap claim has no Git baseline and cannot pass normal verification.")
    return 0


def load_owned_claim(task: str, agent: str) -> tuple[Path, dict[str, Any]]:
    path = claim_path(task, agent)
    if not path.exists():
        raise ValueError(f"No active claim for {task} and {agent}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as error:
        raise ValueError(f"Corrupt claim {path.name}: {error}") from error
    if not isinstance(payload, dict):
        raise ValueError(f"Corrupt claim {path.name}: root must be an object")
    if payload.get("task") != task or payload.get("agent") != agent:
        raise ValueError(f"Claim identity does not match {path.name}")
    payload["_path"] = path
    errors = validate_claims([payload])
    if errors:
        raise ValueError("Invalid claim:\n  " + "\n  ".join(errors))
    return path, payload


def command_heartbeat(args: argparse.Namespace) -> int:
    task = validate_identifier(args.task, "task id")
    agent = validate_identifier(args.agent, "agent id")
    with coordination_lock():
        path, payload = load_owned_claim(task, agent)
        payload.pop("_path", None)
        payload["updated_at"] = now()
        write_json_atomic(path, payload)
    print(f"Heartbeat updated for {task} ({agent})")
    return 0


def validate_handoff(payload: dict[str, Any]) -> list[str]:
    relative = str(payload.get("handoff") or handoff_path(str(payload["task"]), str(payload["agent"])))
    path = ROOT / relative
    if not path.is_file():
        return [f"missing handoff: {relative}"]
    content = path.read_text(encoding="utf-8")
    lines = content.splitlines()
    errors: list[str] = []
    if not lines or lines[0] != "---":
        return [f"handoff {relative} needs YAML-style frontmatter"]
    try:
        closing = lines.index("---", 1)
    except ValueError:
        return [f"handoff {relative} has unclosed frontmatter"]
    frontmatter: dict[str, str] = {}
    scopes: list[str] = []
    in_scopes = False
    for line in lines[1:closing]:
        if line == "scopes:":
            in_scopes = True
            continue
        if in_scopes and line.startswith("  - "):
            scopes.append(line[4:].strip())
            continue
        in_scopes = False
        if ": " in line:
            key, value = line.split(": ", 1)
            frontmatter[key] = value.strip()
    expected_base = payload.get("base_commit") or "none-bootstrap"
    expected = {
        "task": str(payload.get("task")),
        "agent": str(payload.get("agent")),
        "base_commit": str(expected_base),
        "worktree": str(payload.get("worktree")),
    }
    for key, value in expected.items():
        if frontmatter.get(key) != value:
            errors.append(f"handoff {relative} has invalid {key}")
    claimed_scopes = {
        str(scope)
        for scope in payload.get("scopes", [])
        if str(scope) != relative
    }
    if set(scopes) != claimed_scopes:
        errors.append(f"handoff {relative} scopes do not match the claim")
    placeholders = {"TASK-000", "agent-name", "git-sha", "/absolute/path", "repository/path"}
    if any(placeholder in content for placeholder in placeholders):
        errors.append(f"handoff {relative} contains template placeholders")
    required = (
        "## Goal and outcome",
        "## Files changed",
        "## Contracts and decisions",
        "## Verification",
        "## Risks and unfinished work",
        "## Integrator next step",
    )
    for heading in required:
        match = re.search(
            rf"(?ms)^{re.escape(heading)}\s*$\n(.*?)(?=^## |\Z)",
            content,
        )
        if match is None or not match.group(1).strip():
            errors.append(f"handoff {relative} misses content for heading: {heading}")
    return errors


def archive_claim(path: Path, payload: dict[str, Any]) -> None:
    history_name = f"{path.stem}--{time.time_ns()}--{uuid4().hex}.json"
    history_path = HISTORY_DIR / history_name
    active_content = path.read_bytes()
    payload.pop("_path", None)
    try:
        write_json_atomic(history_path, payload)
        path.unlink()
        fsync_directory(path.parent)
    except Exception:
        if not path.exists():
            write_bytes_atomic(path, active_content, mode=0o600)
        if history_path.exists():
            history_path.unlink()
            fsync_directory(history_path.parent)
        raise


def command_release(args: argparse.Namespace) -> int:
    task = validate_identifier(args.task, "task id")
    agent = validate_identifier(args.agent, "agent id")
    bootstrap = bool(getattr(args, "bootstrap", False))
    with coordination_lock():
        path, payload = load_owned_claim(task, agent)
        errors = validate_handoff(payload)
        if bootstrap:
            if git_has_head():
                errors.append("--bootstrap release is forbidden after a baseline HEAD exists")
            payload["verification"] = "bootstrap-unverified"
        else:
            errors.extend(validate_changed_files(agent, [payload]))
            payload["verification"] = "scope-verified"
        if errors:
            raise ValueError("Claim cannot be released:\n  " + "\n  ".join(errors))
        marker = completion_path(task)
        marker_existed = marker.exists()
        if marker_existed:
            existing_marker = json.loads(marker.read_text(encoding="utf-8"))
            if (
                existing_marker.get("task") != task
                or existing_marker.get("agent") != agent
                or existing_marker.get("task_digest") != payload.get("task_digest")
            ):
                raise ValueError(f"Task {task} has a completion marker from another claim")
        task_path, original_task, completed_task = prepare_task_completion(
            payload, marker_exists=marker_existed
        )
        payload["status"] = "released"
        payload["released_at"] = now()
        if not marker_existed:
            write_json_atomic(
                marker,
                {
                    "version": 1,
                    "task": task,
                    "agent": agent,
                    "completed_at": payload["released_at"],
                    "task_digest": payload.get("task_digest"),
                    "worktree": payload.get("worktree"),
                },
            )
        try:
            write_bytes_atomic(task_path, completed_task, mode=0o644)
            archive_claim(path, payload)
        except Exception:
            write_bytes_atomic(task_path, original_task, mode=0o644)
            if not marker_existed and marker.exists():
                marker.unlink()
                fsync_directory(marker.parent)
            raise
    print(f"Released {task} for {agent}")
    return 0


def prepare_task_completion(
    payload: dict[str, Any], *, marker_exists: bool = False
) -> tuple[Path, bytes, bytes]:
    task = str(payload.get("task"))
    tasks = load_tasks()
    if task not in tasks:
        raise ValueError(f"Cannot complete unknown task {task}")
    task_payload, path = tasks[task]
    status = task_payload.get("status")
    if status == "completed" and marker_exists:
        original = path.read_bytes()
        return path, original, original
    if status != "ready":
        raise ValueError(f"Task {task} is not ready for completion")
    if payload.get("version") == 2 and payload.get("task_digest") != task_digest(path):
        raise ValueError(f"Task specification changed after claim: {task}")
    original = path.read_bytes()
    text = original.decode("utf-8")
    updated, replacements = re.subn(
        r'^status = "ready"$', 'status = "completed"', text, count=1, flags=re.MULTILINE
    )
    if replacements != 1:
        raise ValueError(f"Task {task} has no canonical ready status")
    return path, original, updated.encode("utf-8")


def command_abandon(args: argparse.Namespace) -> int:
    task = validate_identifier(args.task, "task id")
    agent = validate_identifier(args.agent, "agent id")
    reason = args.reason.strip()
    if not reason:
        raise ValueError("Abandon reason cannot be empty")
    with coordination_lock():
        path, payload = load_owned_claim(task, agent)
        payload["status"] = "abandoned"
        payload["abandoned_at"] = now()
        payload["reason"] = reason
        archive_claim(path, payload)
    print(f"Abandoned {task} for {agent}")
    return 0


def command_status(args: argparse.Namespace) -> int:
    del args
    with coordination_lock():
        claims = load_claims()
    if not claims:
        print("No active claims.")
        return 0
    print(f"{'TASK':<16} {'AGENT':<20} {'UPDATED':<27} SCOPES")
    for claim in claims:
        raw_scopes = claim.get("scopes", [])
        scopes = raw_scopes if isinstance(raw_scopes, list) else ["<invalid>"]
        print(
            f"{str(claim.get('task', '?')):<16} "
            f"{str(claim.get('agent', '?')):<20} "
            f"{str(claim.get('updated_at', '?')):<27} "
            f"{', '.join(str(item) for item in scopes)}"
        )
    errors = validate_claims(claims)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    return 0


def command_verify(args: argparse.Namespace) -> int:
    with coordination_lock():
        claims = load_claims()
        errors = validate_claims(claims)
        if args.agent:
            validate_identifier(args.agent, "agent id")
            errors.extend(validate_changed_files(args.agent, claims))
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Coordination state is valid.")
    return 0


def validate_claims(claims: list[dict[str, Any]]) -> list[str]:
    errors: list[str] = []
    required = {"version", "task", "agent", "scopes", "status", "created_at", "updated_at"}
    for claim in claims:
        path = claim.get("_path")
        name = path.name if isinstance(path, Path) else "<unknown>"
        missing = required - claim.keys()
        if missing:
            errors.append(f"{name} misses {sorted(missing)}")
            continue
        version = claim.get("version")
        if version not in {1, 2}:
            errors.append(f"{name} has unsupported version {version!r}")
        task = claim.get("task")
        agent = claim.get("agent")
        for value, kind in ((task, "task id"), (agent, "agent id")):
            if not isinstance(value, str):
                errors.append(f"{name} has non-string {kind}")
                continue
            try:
                validate_identifier(value, kind)
            except ValueError as error:
                errors.append(f"{name}: {error}")
        if isinstance(path, Path) and isinstance(task, str) and isinstance(agent, str):
            expected = f"{task}--{agent}.json"
            if path.name != expected:
                errors.append(f"{name} payload identity expects filename {expected}")
        scopes = claim.get("scopes")
        if not isinstance(scopes, list) or not scopes or not all(isinstance(item, str) for item in scopes):
            errors.append(f"{name} has invalid scopes")
        else:
            normalized: list[str] = []
            for scope in scopes:
                try:
                    normalized.append(normalize_scope(scope))
                except ValueError as error:
                    errors.append(f"{name}: {error}")
            if len(normalized) != len(set(normalized)):
                errors.append(f"{name} has duplicate scopes")
        if claim.get("status") != "active":
            errors.append(f"{name} is not active")
        for field in ("created_at", "updated_at"):
            try:
                datetime.fromisoformat(str(claim.get(field)))
            except ValueError:
                errors.append(f"{name} has invalid {field}")
        if version == 2:
            if claim.get("base_commit") is not None and not isinstance(claim.get("base_commit"), str):
                errors.append(f"{name} has invalid base_commit")
            for field in ("worktree", "task_digest", "handoff"):
                if not isinstance(claim.get(field), str) or not claim.get(field):
                    errors.append(f"{name} has invalid {field}")

    for index, left in enumerate(claims):
        for right in claims[index + 1 :]:
            if left.get("agent") == right.get("agent"):
                errors.append(f"agent {left.get('agent')} has more than one active claim")
            if (
                isinstance(left.get("worktree"), str)
                and left.get("worktree") == right.get("worktree")
            ):
                errors.append(f"worktree {left.get('worktree')} has more than one active claim")
            left_scopes = left.get("scopes") if isinstance(left.get("scopes"), list) else []
            right_scopes = right.get("scopes") if isinstance(right.get("scopes"), list) else []
            for left_scope in left_scopes:
                for right_scope in right_scopes:
                    if isinstance(left_scope, str) and isinstance(right_scope, str) and scopes_overlap(
                        left_scope, right_scope
                    ):
                        errors.append(
                            f"overlap: {left.get('agent')}:{left_scope} and "
                            f"{right.get('agent')}:{right_scope}"
                        )
    return errors


def validate_changed_files(agent: str, claims: list[dict[str, Any]]) -> list[str]:
    agent_claims = [claim for claim in claims if claim.get("agent") == agent]
    if not agent_claims:
        return [f"agent {agent} has no active claim"]
    if len(agent_claims) != 1:
        return [f"agent {agent} must have exactly one active claim"]
    claim = agent_claims[0]
    if not git_has_head():
        return ["repository has no baseline HEAD; changed-file verification cannot run"]
    base_commit = claim.get("base_commit")
    if not isinstance(base_commit, str) or not base_commit:
        return [f"claim {claim.get('task')} has no base commit"]
    if Path(str(claim.get("worktree", ""))).resolve() != ROOT.resolve():
        return [f"claim {claim.get('task')} belongs to another worktree"]

    errors: list[str] = []
    try:
        tasks = load_tasks()
    except ValueError as error:
        return [str(error)]
    task = str(claim.get("task"))
    if task not in tasks:
        errors.append(f"claim references unknown task {task}")
    elif claim.get("task_digest") != task_digest(tasks[task][1]):
        errors.append(f"task specification changed after claim: {task}")

    scopes = [str(scope) for scope in claim.get("scopes", [])]
    for path in sorted(git_changed_files(base_commit)):
        if not any(path_in_scope(path, scope) for scope in scopes):
            errors.append(f"changed file outside {agent}'s claim: {path}")
    return errors


def git_has_head() -> bool:
    completed = subprocess.run(
        ["git", "rev-parse", "--verify", "HEAD"],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return completed.returncode == 0


def git_head() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


def git_paths(arguments: list[str]) -> set[str]:
    completed = subprocess.run(
        ["git", *arguments],
        cwd=ROOT,
        capture_output=True,
        check=True,
    )
    return {
        item.decode("utf-8", errors="surrogateescape")
        for item in completed.stdout.split(b"\0")
        if item
    }


def git_changed_files(base_commit: str) -> set[str]:
    common = ["--no-renames", "--name-only", "-z", "--diff-filter=ACDMRTUXB"]
    changed = git_paths(["diff", *common, base_commit, "HEAD"])
    changed.update(git_paths(["diff", *common]))
    changed.update(git_paths(["diff", "--cached", *common]))
    changed.update(git_paths(["ls-files", "--others", "--exclude-standard", "-z"]))
    return changed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Atomic coordination for Malena agents")
    commands = parser.add_subparsers(dest="command", required=True)

    claim = commands.add_parser("claim", help="Atomically claim paths from a ready task")
    claim.add_argument("task")
    claim.add_argument("--agent", required=True)
    claim.add_argument("--scope", action="append", required=True)
    claim.add_argument("--bootstrap", action="store_true", help="Allow initial work without Git HEAD")
    claim.set_defaults(handler=command_claim)

    heartbeat = commands.add_parser("heartbeat", help="Refresh an active claim")
    heartbeat.add_argument("task")
    heartbeat.add_argument("--agent", required=True)
    heartbeat.set_defaults(handler=command_heartbeat)

    release = commands.add_parser("release", help="Verify, archive, and release a claim")
    release.add_argument("task")
    release.add_argument("--agent", required=True)
    release.add_argument("--bootstrap", action="store_true", help="Archive initial unverified work")
    release.set_defaults(handler=command_release)

    abandon = commands.add_parser("abandon", help="Archive an unfinished claim with a reason")
    abandon.add_argument("task")
    abandon.add_argument("--agent", required=True)
    abandon.add_argument("--reason", required=True)
    abandon.set_defaults(handler=command_abandon)

    status = commands.add_parser("status", help="List active claims")
    status.set_defaults(handler=command_status)

    verify = commands.add_parser("verify", help="Validate claims and changed-file ownership")
    verify.add_argument("--agent", required=True)
    verify.set_defaults(handler=command_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    CLAIMS_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    COMPLETIONS_DIR.mkdir(parents=True, exist_ok=True)
    args = build_parser().parse_args(argv)
    try:
        return int(args.handler(args))
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
