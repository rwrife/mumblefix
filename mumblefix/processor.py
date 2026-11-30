"""Shared audio processing chain for file and live inputs."""

import numpy as np

from mumblefix.core.dsp import compressor, eq_tilt, limiter
from mumblefix.core.loudness import gain_for_target


def process_audio(samples: np.ndarray, sample_rate: int, intensity: float, target_dbfs: float = -24.0) -> np.ndarray:
    if not 0 <= intensity <= 1:
        raise ValueError("intensity must be between 0 and 1")
    equalized = eq_tilt(samples, sample_rate, intensity)
    compressed = compressor(
        equalized,
        sample_rate,
        threshold=-24.0 - 8.0 * intensity,
        ratio=1.0 + 4.0 * intensity,
    )
    normalized = compressed * gain_for_target(compressed, target_dbfs)
    return limiter(normalized)
