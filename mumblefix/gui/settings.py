"""Persist the last selected GUI preset and intensity."""

import json
import math
import os
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile

from mumblefix.core.presets import PRESET_INTENSITIES


@dataclass(frozen=True)
class Settings:
    intensity: float = PRESET_INTENSITIES["tv"]
    preset: str | None = "tv"

    def __post_init__(self) -> None:
        if isinstance(self.intensity, bool) or not isinstance(self.intensity, (int, float)):
            raise ValueError("intensity must be a number between 0 and 1")
        if not math.isfinite(self.intensity) or not 0 <= self.intensity <= 1:
            raise ValueError("intensity must be a number between 0 and 1")
        if self.preset is not None and self.preset not in PRESET_INTENSITIES:
            raise ValueError(f"unknown preset: {self.preset}")


def settings_path() -> Path:
    base = Path(os.environ["APPDATA"]) if os.environ.get("APPDATA") else Path.home() / ".config"
    return base / "mumblefix" / "gui.json"


def load_settings(path: Path, default: Settings | None = None) -> Settings:
    try:
        with path.open(encoding="utf-8") as source:
            data = json.load(source)
    except FileNotFoundError:
        return default or Settings()
    if not isinstance(data, dict) or set(data) != {"intensity", "preset"}:
        raise ValueError("GUI settings must contain intensity and preset")
    return Settings(**data)


def save_settings(path: Path, settings: Settings) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
            temporary = Path(output.name)
            json.dump({"intensity": settings.intensity, "preset": settings.preset}, output)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
