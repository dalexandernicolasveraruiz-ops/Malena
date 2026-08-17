from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True, slots=True)
class TrainingExample:
    text: str
    label: str
    approved: bool
    source: str
    created_at: str

    def __post_init__(self) -> None:
        for name in ("text", "label", "source", "created_at"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip() or value != value.strip():
                raise TypeError(f"{name} debe ser texto no vacio y normalizado")
        if type(self.approved) is not bool:
            raise TypeError("approved debe ser booleano")
        if not re.fullmatch(r"[a-z][a-z0-9_]*(?:[.-][a-z0-9_]+)*", self.label):
            raise ValueError(f"Etiqueta invalida: {self.label!r}")
        try:
            created_at = datetime.fromisoformat(self.created_at)
        except ValueError as error:
            raise ValueError("created_at debe ser una fecha ISO 8601") from error
        if created_at.tzinfo is None:
            raise ValueError("created_at debe incluir zona horaria")

    @classmethod
    def approved_example(cls, text: str, label: str, *, source: str) -> "TrainingExample":
        clean_text = text.strip()
        clean_label = label.strip()
        if not clean_text or not clean_label:
            raise ValueError("Texto y etiqueta son obligatorios")
        clean_source = source.strip()
        if not clean_source:
            raise ValueError("El origen es obligatorio")
        return cls(
            text=clean_text,
            label=clean_label,
            approved=True,
            source=clean_source,
            created_at=datetime.now(UTC).isoformat(),
        )


class ExampleStore:
    """Append-only JSONL store suitable for review and versioning."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def append(self, example: TrainingExample) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        payload = json.dumps(asdict(example), ensure_ascii=False, sort_keys=True)
        descriptor = os.open(self._path, os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
        try:
            os.fchmod(descriptor, 0o600)
            os.write(descriptor, f"{payload}\n".encode("utf-8"))
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

    def approved(self) -> Iterator[TrainingExample]:
        if not self._path.exists():
            return
        with self._path.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, start=1):
                if not line.strip():
                    continue
                try:
                    payload = json.loads(line)
                    if not isinstance(payload, dict):
                        raise TypeError("la raiz debe ser un objeto")
                    expected = {"text", "label", "approved", "source", "created_at"}
                    if set(payload) != expected:
                        raise TypeError("campos desconocidos o ausentes")
                    example = TrainingExample(**payload)
                except (json.JSONDecodeError, TypeError, ValueError) as error:
                    raise ValueError(f"Ejemplo invalido en linea {line_number}: {error}") from error
                if example.approved is True:
                    yield example
