from __future__ import annotations

import argparse
import hmac
import json
import shutil
import sqlite3
import sys
from pathlib import Path

from malena import __version__
from malena.adapters.planners import OfflinePlanner
from malena.adapters.sqlite_memory import LazySQLiteMemory
from malena.automations.engine import AutomationEngine
from malena.automations.registry import AutomationRegistry
from malena.config import environment_path, resolve_paths
from malena.core.confirmation import ConfirmationManager, canonical_call_hash
from malena.core.models import AssistantResponse, RouteKind, Utterance
from malena.core.orchestrator import Orchestrator
from malena.core.policy import PolicyEngine
from malena.core.router import DeterministicRouter
from malena.skills.builtin import build_registry


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="malena", description="Asistente local Malena")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)

    ask = commands.add_parser("ask", help="Procesa una orden de texto")
    ask.add_argument("text")
    ask.add_argument("--dry-run", action="store_true", help="No ejecuta efectos laterales")
    ask.add_argument(
        "--confirm",
        action="store_true",
        help="Muestra y solicita confirmacion exacta para una accion de riesgo medio",
    )

    commands.add_parser("doctor", help="Comprueba el entorno local")

    memory = commands.add_parser("memory", help="Inspecciona la memoria explicita")
    memory_commands = memory.add_subparsers(dest="memory_command", required=True)
    memory_commands.add_parser("list", help="Lista recuerdos")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run_command(args)
    except Exception:
        print(
            "Malena no pudo completar la operacion de forma segura. "
            "Ejecuta 'malena doctor' para revisar el entorno.",
            file=sys.stderr,
        )
        return 1


def run_command(args: argparse.Namespace) -> int:
    if args.command == "doctor":
        return run_doctor()

    paths = resolve_paths()
    if args.command == "memory":
        with LazySQLiteMemory(paths.database) as memory:
            for key, value in memory.list_all():
                print(f"{key}: {value}")
            return 0

    utterance = Utterance.create(args.text)
    router = DeterministicRouter()
    deterministic_route = router.route(utterance)
    automation = None
    if deterministic_route.kind is RouteKind.UNKNOWN:
        automation_dir = environment_path(
            "MALENA_AUTOMATION_DIR",
            Path(__file__).resolve().parents[2] / "automations",
        )
        automations = AutomationRegistry.from_directory(automation_dir)
        automation = automations.match(args.text)
    with LazySQLiteMemory(paths.database) as memory:
        registry = build_registry(memory)
        policy = PolicyEngine()
        if automation is not None:
            engine = AutomationEngine(registry, policy)
            result = engine.preview(automation) if args.dry_run else engine.execute(automation)
            print(result.message)
            for step in result.steps:
                print(f"- {step.message}")
            return 0 if result.success else 1

        confirmations = ConfirmationManager()
        orchestrator = Orchestrator(
            router,
            registry,
            policy,
            planner=OfflinePlanner(),
            confirmations=confirmations,
        )
        response = orchestrator.handle(utterance, dry_run=args.dry_run)
        print(response.text)
        if response.requires_confirmation and args.confirm:
            if response.call is None or response.confirmation_token is None:
                print("No se pudo generar una confirmacion exacta.")
                return 2
            code = canonical_call_hash(response.call)[:12].upper()
            print(f"Accion: {response.call.name}")
            print(
                "Argumentos: "
                + json.dumps(
                    dict(response.call.arguments),
                    ensure_ascii=False,
                    separators=(",", ":"),
                    sort_keys=True,
                )
            )
            if response.confirmation_expires_at is not None:
                print(f"Expira: {response.confirmation_expires_at.isoformat()}")
            print(f"Codigo de confirmacion: {code}")
            try:
                entered = input("Escribe el codigo exacto para continuar: ").strip().upper()
            except EOFError:
                print("Confirmacion cancelada.")
                return 2
            if not hmac.compare_digest(entered, code):
                print("Confirmacion cancelada: el codigo no coincide.")
                return 2
            response = orchestrator.handle(
                utterance,
                confirmation_token=response.confirmation_token,
            )
            print(response.text)
        return response_exit_code(response, dry_run=args.dry_run)


def response_exit_code(response: AssistantResponse, *, dry_run: bool) -> int:
    if response.requires_confirmation or response.route_kind is RouteKind.UNKNOWN:
        return 2
    if response.result is not None:
        return 0 if response.result.success else 1
    if dry_run and response.call is not None:
        return 0
    return 0 if response.route_kind is RouteKind.RESPONSE else 1


def run_doctor() -> int:
    with sqlite3.connect(":memory:") as connection:
        has_fts5 = bool(
            connection.execute("SELECT sqlite_compileoption_used('ENABLE_FTS5')").fetchone()[0]
        )
    checks = {
        "Python >= 3.12": sys.version_info >= (3, 12),
        "SQLite FTS5": has_fts5,
        "Omarchy": shutil.which("omarchy") is not None,
        "Voxtype": shutil.which("voxtype") is not None,
        "Ollama (opcional por ahora)": shutil.which("ollama") is not None,
    }
    for name, ok in checks.items():
        marker = "OK" if ok else "PENDIENTE"
        print(f"[{marker}] {name}")
    paths = resolve_paths()
    print(f"[INFO] Base de datos: {paths.database}")
    required = [checks["Python >= 3.12"], checks["SQLite FTS5"], checks["Omarchy"], checks["Voxtype"]]
    return 0 if all(required) else 1


if __name__ == "__main__":
    raise SystemExit(main())
