"""Built-in dialogue enhancement presets."""

PRESET_INTENSITIES = {"night": 0.85, "tv": 0.55, "cinema": 0.15}


def resolve_intensity(preset: str, intensity: float | None = None) -> float:
    if preset not in PRESET_INTENSITIES:
        raise ValueError(f"unknown preset: {preset}")
    value = PRESET_INTENSITIES[preset] if intensity is None else intensity
    if not 0 <= value <= 1:
        raise ValueError("intensity must be between 0 and 1")
    return value
