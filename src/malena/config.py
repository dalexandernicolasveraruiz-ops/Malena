from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Paths:
    data_dir: Path
    state_dir: Path
    config_dir: Path

    @property
    def database(self) -> Path:
        return self.data_dir / "malena.db"


def resolve_paths() -> Paths:
    home = Path.home()
    data_home = environment_path("XDG_DATA_HOME", home / ".local/share")
    state_home = environment_path("XDG_STATE_HOME", home / ".local/state")
    config_home = environment_path("XDG_CONFIG_HOME", home / ".config")
    return Paths(
        data_dir=environment_path("MALENA_DATA_DIR", data_home / "malena"),
        state_dir=environment_path("MALENA_STATE_DIR", state_home / "malena"),
        config_dir=environment_path("MALENA_CONFIG_DIR", config_home / "malena"),
    )


def environment_path(name: str, default: Path) -> Path:
    raw = os.environ.get(name)
    if raw is None:
        path = default
    else:
        if not raw.strip():
            raise ValueError(f"{name} no puede estar vacia")
        path = Path(raw).expanduser()
    if not path.is_absolute():
        raise ValueError(f"{name} debe ser una ruta absoluta")
    return path
