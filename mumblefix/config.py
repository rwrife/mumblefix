"""Load and validate per-user mumblefix settings."""

import math
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from mumblefix.core.presets import PRESET_INTENSITIES


CONFIG_PATH = Path.home() / ".mumblefix.toml"


class ConfigError(ValueError):
    """Invalid mumblefix configuration."""


@dataclass(frozen=True)
class AudioProfile:
    preset: str
    intensity: float | None = None


@dataclass(frozen=True)
class AppConfig:
    default_device: str | None = None
    default_intensity: float | None = None
    default_preset: str = "tv"
    target_dbfs: float = -24.0
    preset_intensities: dict[str, float] | None = None
    profiles: dict[str, AudioProfile] | None = None

    def intensity_for(self, preset: str, override: float | None = None) -> float:
        if preset not in PRESET_INTENSITIES:
            raise ConfigError(f"unknown preset: {preset}")
        configured = (self.preset_intensities or {}).get(preset)
        value = override if override is not None else configured
        if value is None:
            value = self.default_intensity
        if value is None:
            value = PRESET_INTENSITIES[preset]
        return _bounded_number(value, "intensity", 0, 1)

    def profile_for(self, active_apps: list[str]) -> tuple[str, float] | None:
        profiles = {normalize_app_id(name): profile for name, profile in (self.profiles or {}).items()}
        for app in active_apps:
            profile = profiles.get(normalize_app_id(app))
            if profile is not None:
                return profile.preset, self.intensity_for(profile.preset, profile.intensity)
        return None


def normalize_app_id(identifier: str) -> str:
    name = identifier.strip().replace("\\", "/").rsplit("/", 1)[-1].casefold()
    return name[:-4] if name.endswith(".exe") else name


def _bounded_number(value: Any, name: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{name} must be a number between {minimum} and {maximum}")
    number = float(value)
    if not math.isfinite(number) or not minimum <= number <= maximum:
        raise ConfigError(f"{name} must be a number between {minimum} and {maximum}")
    return number


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    if not path.exists():
        return AppConfig()
    try:
        with path.open("rb") as config_file:
            raw = tomllib.load(config_file)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(f"invalid TOML: {error}") from error

    allowed = {"default_device", "default_intensity", "default_preset", "target_dbfs", "presets", "profiles"}
    unknown = set(raw) - allowed
    if unknown:
        raise ConfigError(f"unknown setting(s): {', '.join(sorted(unknown))}")

    device = raw.get("default_device")
    if device is not None and (not isinstance(device, str) or not device.strip()):
        raise ConfigError("default_device must be a non-empty device name")

    default_preset = raw.get("default_preset", "tv")
    if not isinstance(default_preset, str) or default_preset not in PRESET_INTENSITIES:
        raise ConfigError(f"default_preset must be one of: {', '.join(PRESET_INTENSITIES)}")

    default_intensity = raw.get("default_intensity")
    if default_intensity is not None:
        default_intensity = _bounded_number(default_intensity, "default_intensity", 0, 1)

    target_dbfs = _bounded_number(raw.get("target_dbfs", -24), "target_dbfs", -80, 0)
    raw_presets = raw.get("presets", {})
    if not isinstance(raw_presets, dict):
        raise ConfigError("presets must be a table")
    overrides: dict[str, float] = {}
    for name, options in raw_presets.items():
        if name not in PRESET_INTENSITIES:
            raise ConfigError(f"unknown preset: {name}")
        if not isinstance(options, dict) or set(options) != {"intensity"}:
            raise ConfigError(f"presets.{name} must contain only an intensity setting")
        overrides[name] = _bounded_number(options["intensity"], f"presets.{name}.intensity", 0, 1)

    raw_profiles = raw.get("profiles", {})
    if not isinstance(raw_profiles, dict):
        raise ConfigError("profiles must be a table")
    profiles: dict[str, AudioProfile] = {}
    for app_id, options in raw_profiles.items():
        if not isinstance(app_id, str) or not normalize_app_id(app_id):
            raise ConfigError("profile names must be non-empty application identifiers")
        if not isinstance(options, dict) or set(options) - {"preset", "intensity"} or "preset" not in options:
            raise ConfigError(f"profiles.{app_id} must contain a preset and optional intensity")
        preset = options["preset"]
        if not isinstance(preset, str) or preset not in PRESET_INTENSITIES:
            raise ConfigError(f"profiles.{app_id}.preset must be one of: {', '.join(PRESET_INTENSITIES)}")
        intensity = options.get("intensity")
        if intensity is not None:
            intensity = _bounded_number(intensity, f"profiles.{app_id}.intensity", 0, 1)
        profiles[app_id] = AudioProfile(preset, intensity)

    return AppConfig(device, default_intensity, default_preset, target_dbfs, overrides, profiles)
