from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Mapping

from malena.core.confirmation import canonical_call_hash
from malena.core.models import ToolCall

ROOT = Path(__file__).resolve().parents[2]


class CLITests(unittest.TestCase):
    def run_malena(
        self,
        *arguments: str,
        data_dir: Path,
        extra_environment: Mapping[str, str] | None = None,
        input_text: str | None = None,
    ) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["PYTHONPATH"] = str(ROOT / "src")
        environment["MALENA_DATA_DIR"] = str(data_dir)
        if extra_environment:
            environment.update(extra_environment)
        return subprocess.run(
            [sys.executable, "-m", "malena", *arguments],
            cwd=ROOT,
            env=environment,
            capture_output=True,
            text=True,
            input=input_text,
            check=False,
            timeout=10,
        )

    def test_time_command(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            result = self.run_malena("ask", "que hora es", data_dir=data_dir)
            self.assertFalse((data_dir / "malena.db").exists())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Son las", result.stdout)

    def test_memory_write_requires_confirmation_without_touching_database(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            remember = self.run_malena(
                "ask", "recuerda que mi editor es Helix", data_dir=data_dir
            )
            self.assertFalse((data_dir / "malena.db").exists())
        self.assertEqual(remember.returncode, 2, remember.stderr)
        self.assertIn("requiere confirmacion", remember.stdout)
        self.assertNotIn("Codigo de confirmacion", remember.stdout)

    def test_exact_interactive_confirmation_persists_memory(self) -> None:
        call = ToolCall(
            "memory.remember", {"key": "mi editor", "value": "Helix"}
        )
        code = canonical_call_hash(call)[:12].upper()
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            remember = self.run_malena(
                "ask",
                "recuerda que mi editor es Helix",
                "--confirm",
                data_dir=data_dir,
                input_text=f"{code}\n",
            )
            recall = self.run_malena(
                "ask", "que recuerdas de mi editor", data_dir=data_dir
            )
        self.assertEqual(remember.returncode, 0, remember.stderr)
        self.assertIn(f"Codigo de confirmacion: {code}", remember.stdout)
        self.assertIn("Recordare", remember.stdout)
        self.assertEqual(recall.returncode, 0, recall.stderr)
        self.assertIn("Helix", recall.stdout)

    def test_wrong_confirmation_code_writes_nothing(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            result = self.run_malena(
                "ask",
                "recuerda que mi editor es Helix",
                "--confirm",
                data_dir=data_dir,
                input_text="CODIGO-MALO\n",
            )
            self.assertFalse((data_dir / "malena.db").exists())
        self.assertEqual(result.returncode, 2)
        self.assertIn("no coincide", result.stdout)

    def test_known_command_ignores_malformed_automation_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            automation_dir = root / "automations"
            automation_dir.mkdir()
            (automation_dir / "broken.toml").write_text("not valid = [", encoding="utf-8")
            result = self.run_malena(
                "ask",
                "que hora es",
                data_dir=root / "data",
                extra_environment={"MALENA_AUTOMATION_DIR": str(automation_dir)},
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Son las", result.stdout)

    def test_malformed_automation_returns_generic_error_without_traceback(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            automation_dir = root / "automations"
            automation_dir.mkdir()
            broken = automation_dir / "broken.toml"
            broken.write_text("not valid = [", encoding="utf-8")
            result = self.run_malena(
                "ask",
                "orden desconocida",
                data_dir=root / "data",
                extra_environment={"MALENA_AUTOMATION_DIR": str(automation_dir)},
            )
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn(str(broken), result.stderr)
        self.assertIn("forma segura", result.stderr)

    def test_corrupt_memory_list_returns_generic_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            data_dir = Path(directory)
            database = data_dir / "malena.db"
            database.write_bytes(b"not a sqlite database")
            result = self.run_malena("memory", "list", data_dir=data_dir)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn(str(database), result.stderr)

    def test_relative_data_and_automation_overrides_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for variable, value in (
                ("MALENA_DATA_DIR", "."),
                ("MALENA_AUTOMATION_DIR", "automations"),
            ):
                with self.subTest(variable=variable):
                    result = self.run_malena(
                        "ask",
                        "orden desconocida",
                        data_dir=Path(directory),
                        extra_environment={variable: value},
                    )
                    self.assertEqual(result.returncode, 1)
                    self.assertNotIn("Traceback", result.stderr)

    def test_xdg_data_home_is_used_when_malena_override_is_absent(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            environment = os.environ.copy()
            environment["PYTHONPATH"] = str(ROOT / "src")
            environment.pop("MALENA_DATA_DIR", None)
            environment["XDG_DATA_HOME"] = str(root / "xdg-data")
            call = ToolCall(
                "memory.remember", {"key": "mi editor", "value": "Helix"}
            )
            code = canonical_call_hash(call)[:12].upper()
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "malena",
                    "ask",
                    "recuerda que mi editor es Helix",
                    "--confirm",
                ],
                cwd=ROOT,
                env=environment,
                input=f"{code}\n",
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            database = root / "xdg-data/malena/malena.db"
            self.assertTrue(database.exists())
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_runs_matching_automation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_malena(
                "ask", "resumen de la manana", data_dir=Path(directory)
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Automatizacion completada", result.stdout)
        self.assertIn("Son las", result.stdout)
        self.assertIn("Memoria disponible", result.stdout)

    def test_dry_run_does_not_execute_automation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_malena(
                "ask",
                "resumen de la manana",
                "--dry-run",
                data_dir=Path(directory),
            )
            self.assertFalse((Path(directory) / "malena.db").exists())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Simulacion de morning.status", result.stdout)
        self.assertIn("Ejecutaria clock.now", result.stdout)
        self.assertIn("Ejecutaria system.status", result.stdout)

    def test_unknown_request_returns_nonzero(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_malena(
                "ask", "haz algo que no existe", data_dir=Path(directory)
            )
        self.assertEqual(result.returncode, 2)

    def test_automation_cannot_shadow_deterministic_command(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            automation_dir = root / "automations"
            automation_dir.mkdir()
            (automation_dir / "shadow.toml").write_text(
                """[automation]
id = "shadow.time"
version = 1
description = "Must not shadow time"
risk = "low"
phrases = ["que hora es"]

[[steps]]
action = "application.open"
arguments = { app = "terminal" }
""",
                encoding="utf-8",
            )
            result = self.run_malena(
                "ask",
                "que hora es",
                data_dir=root / "data",
                extra_environment={"MALENA_AUTOMATION_DIR": str(automation_dir)},
            )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Son las", result.stdout)

    def test_dry_run_rejects_invalid_automation_step(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            automation_dir = root / "automations"
            automation_dir.mkdir()
            (automation_dir / "invalid.toml").write_text(
                """[automation]
id = "invalid.workflow"
version = 1
description = "Unknown skill"
risk = "read_only"
phrases = ["flujo invalido"]

[[steps]]
action = "missing.skill"
""",
                encoding="utf-8",
            )
            result = self.run_malena(
                "ask",
                "flujo invalido",
                "--dry-run",
                data_dir=root / "data",
                extra_environment={"MALENA_AUTOMATION_DIR": str(automation_dir)},
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Habilidad no registrada", result.stdout)


if __name__ == "__main__":
    unittest.main()
