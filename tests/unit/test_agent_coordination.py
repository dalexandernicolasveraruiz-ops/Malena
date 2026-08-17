from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from tools import agent_coordination as coordination


def run_git(directory: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", *arguments],
        cwd=directory,
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


class ScopeTests(unittest.TestCase):
    def test_parent_and_child_overlap(self) -> None:
        self.assertTrue(coordination.scopes_overlap("src/malena", "src/malena/core"))

    def test_sibling_scopes_do_not_overlap(self) -> None:
        self.assertFalse(coordination.scopes_overlap("src/malena/core", "src/malena/skills"))

    def test_rejects_parent_traversal_empty_and_root(self) -> None:
        for scope in ("../outside", "", "."):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                coordination.normalize_scope(scope)

    def test_rejects_ambiguous_identifier_separator(self) -> None:
        with self.assertRaises(ValueError):
            coordination.validate_identifier("agent--other", "agent id")

    def test_verify_requires_agent_identity(self) -> None:
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            coordination.build_parser().parse_args(["verify"])


class CoordinationFixture(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.claims = self.root / "coordination/claims"
        self.history = self.root / "coordination/history"
        self.completions = self.root / "coordination/completions"
        self.tasks = self.root / ".agents/tasks"
        self.handoffs = self.root / ".agents/handoffs"
        self.claims.mkdir(parents=True)
        self.history.mkdir(parents=True)
        self.completions.mkdir(parents=True)
        self.tasks.mkdir(parents=True)
        self.handoffs.mkdir(parents=True)
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(coordination, "ROOT", self.root))
        self.stack.enter_context(patch.object(coordination, "CLAIMS_DIR", self.claims))
        self.stack.enter_context(patch.object(coordination, "HISTORY_DIR", self.history))
        self.stack.enter_context(
            patch.object(coordination, "COMPLETIONS_DIR", self.completions)
        )
        self.stack.enter_context(
            patch.object(coordination, "LOCK_PATH", self.root / "coordination/lock")
        )
        self.stack.enter_context(patch.object(coordination, "TASKS_DIR", self.tasks))
        self.stack.enter_context(patch.object(coordination, "HANDOFFS_DIR", self.handoffs))
        self.has_head = self.stack.enter_context(
            patch.object(coordination, "git_has_head", return_value=True)
        )
        self.stack.enter_context(patch.object(coordination, "git_head", return_value="a" * 40))
        self.changed = self.stack.enter_context(
            patch.object(coordination, "git_changed_files", return_value=set())
        )
        self.stack.enter_context(redirect_stdout(StringIO()))

    def tearDown(self) -> None:
        self.stack.close()
        self.temporary.cleanup()

    def create_task(
        self,
        task: str,
        allowed: list[str],
        *,
        status: str = "ready",
        depends_on: list[str] | None = None,
    ) -> None:
        dependencies = depends_on or []
        quoted_allowed = ", ".join(json.dumps(item) for item in allowed)
        quoted_dependencies = ", ".join(json.dumps(item) for item in dependencies)
        (self.tasks / f"{task}-test.toml").write_text(
            f'id = "{task}"\n'
            f'title = "Test"\n'
            f'status = "{status}"\n'
            f'area = "governance"\n'
            f'depends_on = [{quoted_dependencies}]\n'
            f'goal = "Test"\n'
            f'allowed_paths = [{quoted_allowed}]\n'
            f'acceptance = ["Pass"]\n',
            encoding="utf-8",
        )

    @staticmethod
    def claim_args(task: str, agent: str, *scopes: str, bootstrap: bool = False) -> argparse.Namespace:
        return argparse.Namespace(task=task, agent=agent, scope=list(scopes), bootstrap=bootstrap)

    @staticmethod
    def release_args(task: str, agent: str, bootstrap: bool = False) -> argparse.Namespace:
        return argparse.Namespace(task=task, agent=agent, bootstrap=bootstrap)

    def create_handoff(self, task: str, agent: str) -> None:
        claim = json.loads(
            coordination.claim_path(task, agent).read_text(encoding="utf-8")
        )
        relative = coordination.handoff_path(task, agent)
        scopes = [scope for scope in claim["scopes"] if scope != relative]
        scope_lines = "\n".join(f"  - {scope}" for scope in scopes)
        content = f"""---
task: {task}
agent: {agent}
base_commit: {claim['base_commit'] or 'none-bootstrap'}
worktree: {claim['worktree']}
scopes:
{scope_lines}
---

# Handoff: {task}

## Goal and outcome
Complete and verified.
## Files changed
Claimed files only.
## Contracts and decisions
None.
## Verification
All focused checks passed.
## Risks and unfinished work
None known.
## Integrator next step
Review the archived result.
"""
        (self.handoffs / f"{task}--{agent}.md").write_text(content, encoding="utf-8")


class ClaimTests(CoordinationFixture):
    def test_conflicting_claim_is_rejected(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        self.create_task("TASK-101", ["src/malena/core/router.py"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        with self.assertRaises(ValueError):
            coordination.command_claim(
                self.claim_args("TASK-101", "agent-b", "src/malena/core/router.py")
            )

    def test_one_agent_cannot_hold_two_claims(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        self.create_task("TASK-101", ["src/malena/skills"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        with self.assertRaises(ValueError):
            coordination.command_claim(
                self.claim_args("TASK-101", "agent-a", "src/malena/skills")
            )

    def test_one_worktree_cannot_hold_two_agents(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        self.create_task("TASK-101", ["src/malena/skills"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        with self.assertRaisesRegex(ValueError, "Worktree"):
            coordination.command_claim(
                self.claim_args("TASK-101", "agent-b", "src/malena/skills")
            )

    def test_unknown_blocked_and_out_of_task_scope_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            coordination.command_claim(self.claim_args("TASK-404", "agent-a", "src"))
        self.create_task("TASK-100", ["src/malena/core"], status="blocked")
        with self.assertRaises(ValueError):
            coordination.command_claim(
                self.claim_args("TASK-100", "agent-a", "src/malena/core")
            )
        self.create_task("TASK-101", ["src/malena/core"])
        with self.assertRaises(ValueError):
            coordination.command_claim(
                self.claim_args("TASK-101", "agent-a", "src/malena/skills")
            )

    def test_claim_requires_head_unless_bootstrap_is_explicit(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        self.has_head.return_value = False
        with self.assertRaises(ValueError):
            coordination.command_claim(
                self.claim_args("TASK-100", "agent-a", "src/malena/core")
            )
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core", bootstrap=True)
        )
        payload = json.loads(next(self.claims.glob("*.json")).read_text(encoding="utf-8"))
        self.assertIsNone(payload["base_commit"])

    def test_dirty_requested_scope_is_rejected(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        self.changed.return_value = {"src/malena/core/router.py", "README.md"}
        with self.assertRaises(ValueError):
            coordination.command_claim(
                self.claim_args("TASK-100", "agent-a", "src/malena/core")
            )

    def test_release_requires_handoff_then_archives_uniquely(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        with self.assertRaises(ValueError):
            coordination.command_release(self.release_args("TASK-100", "agent-a"))
        self.create_handoff("TASK-100", "agent-a")
        coordination.command_release(self.release_args("TASK-100", "agent-a"))
        self.assertEqual(list(self.claims.glob("*.json")), [])
        self.assertEqual(len(list(self.history.glob("*.json"))), 1)
        self.assertEqual(len(list(self.completions.glob("*.json"))), 1)
        task = next(self.tasks.glob("*.toml")).read_text(encoding="utf-8")
        self.assertIn('status = "completed"', task)

    def test_shared_completion_blocks_stale_ready_task(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        self.create_handoff("TASK-100", "agent-a")
        coordination.command_release(self.release_args("TASK-100", "agent-a"))
        task_path = next(self.tasks.glob("*.toml"))
        task_path.write_text(
            task_path.read_text(encoding="utf-8").replace(
                'status = "completed"', 'status = "ready"'
            ),
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "shared completion"):
            coordination.command_claim(
                self.claim_args("TASK-100", "agent-b", "src/malena/core")
            )

    def test_release_failure_restores_ready_task_and_active_claim(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        self.create_handoff("TASK-100", "agent-a")
        with patch.object(coordination, "archive_claim", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                coordination.command_release(self.release_args("TASK-100", "agent-a"))
        task = next(self.tasks.glob("*.toml")).read_text(encoding="utf-8")
        self.assertIn('status = "ready"', task)
        self.assertEqual(len(list(self.claims.glob("*.json"))), 1)
        self.assertEqual(list(self.completions.glob("*.json")), [])

    def test_partial_archive_failure_restores_claim_task_and_marker(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        self.create_handoff("TASK-100", "agent-a")
        original_fsync = coordination.fsync_directory
        failed = False

        def fail_claim_fsync(path: Path) -> None:
            nonlocal failed
            if path == self.claims and not failed:
                failed = True
                raise OSError("simulated claim-directory fsync failure")
            original_fsync(path)

        with patch.object(coordination, "fsync_directory", side_effect=fail_claim_fsync):
            with self.assertRaises(OSError):
                coordination.command_release(self.release_args("TASK-100", "agent-a"))
        task = next(self.tasks.glob("*.toml")).read_text(encoding="utf-8")
        self.assertIn('status = "ready"', task)
        self.assertEqual(len(list(self.claims.glob("*.json"))), 1)
        self.assertEqual(list(self.history.glob("*.json")), [])
        self.assertEqual(list(self.completions.glob("*.json")), [])

    def test_history_fsync_failure_removes_orphan_and_retry_is_unique(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        self.create_handoff("TASK-100", "agent-a")
        original_fsync = coordination.fsync_directory
        failed = False

        def fail_history_fsync(path: Path) -> None:
            nonlocal failed
            if path == self.history and not failed:
                failed = True
                raise OSError("simulated history-directory fsync failure")
            original_fsync(path)

        with patch.object(coordination, "fsync_directory", side_effect=fail_history_fsync):
            with self.assertRaises(OSError):
                coordination.command_release(self.release_args("TASK-100", "agent-a"))
        task = next(self.tasks.glob("*.toml")).read_text(encoding="utf-8")
        self.assertIn('status = "ready"', task)
        self.assertEqual(len(list(self.claims.glob("*.json"))), 1)
        self.assertEqual(list(self.history.glob("*.json")), [])
        self.assertEqual(list(self.completions.glob("*.json")), [])

        coordination.command_release(self.release_args("TASK-100", "agent-a"))
        self.assertEqual(len(list(self.history.glob("*.json"))), 1)

    def test_placeholder_handoff_is_rejected(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        (self.handoffs / "TASK-100--agent-a.md").write_text(
            "---\ntask: TASK-000\n---\n", encoding="utf-8"
        )
        with self.assertRaisesRegex(ValueError, "handoff"):
            coordination.command_release(self.release_args("TASK-100", "agent-a"))

    def test_changed_task_spec_invalidates_verification(self) -> None:
        self.create_task("TASK-100", ["src/malena/core"])
        coordination.command_claim(
            self.claim_args("TASK-100", "agent-a", "src/malena/core")
        )
        task_path = next(self.tasks.glob("*.toml"))
        task_path.write_text(task_path.read_text(encoding="utf-8") + "\n# changed\n", encoding="utf-8")
        errors = coordination.validate_changed_files("agent-a", coordination.load_claims())
        self.assertTrue(any("specification changed" in error for error in errors))


class GitTests(unittest.TestCase):
    def initialize_repository(self, directory: Path) -> str:
        run_git(directory, "init", "-b", "main")
        (directory / "tracked.txt").write_text("one\n", encoding="utf-8")
        run_git(directory, "add", "tracked.txt")
        run_git(
            directory,
            "-c",
            "user.name=Malena Test",
            "-c",
            "user.email=malena@example.invalid",
            "commit",
            "-m",
            "baseline",
        )
        return run_git(directory, "rev-parse", "HEAD")

    def test_deleted_files_are_reported(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = self.initialize_repository(root)
            (root / "tracked.txt").unlink()
            with patch.object(coordination, "ROOT", root):
                self.assertIn("tracked.txt", coordination.git_changed_files(base))

    def test_worktrees_resolve_the_same_coordination_directory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            parent = Path(directory)
            root = parent / "main"
            root.mkdir()
            self.initialize_repository(root)
            worktree = parent / "worker"
            run_git(root, "worktree", "add", "-b", "worker", str(worktree))
            self.assertEqual(
                coordination.coordination_directory(root),
                coordination.coordination_directory(worktree),
            )


if __name__ == "__main__":
    unittest.main()
