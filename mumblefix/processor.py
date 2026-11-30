"""Shared audio processing chain for file and live inputs."""

import numpy as np

from mumblefix.core.dsp import compressor, eq_tilt, limiter
from mumblefix.core.loudness import gain_for_target, measure_loudness


def process_audio(samples: np.ndarray, sample_rate: int, intensity: float, target_dbfs: float = -24.0) -> np.ndarray:
    processed = process_compressed(samples, sample_rate, intensity)
    normalized = processed * gain_for_target(processed, target_dbfs)
    return limiter(normalized)


def process_live_block(samples: np.ndarray, sample_rate: int, intensity: float) -> np.ndarray:
    """Apply the shared EQ, compression, and peak-limiting chain to one live block."""
    if not 0 <= intensity <= 1:
        raise ValueError("intensity must be between 0 and 1")
    return limiter(process_compressed(samples, sample_rate, intensity))


def process_compressed(samples: np.ndarray, sample_rate: int, intensity: float) -> np.ndarray:
    if not 0 <= intensity <= 1:
        raise ValueError("intensity must be between 0 and 1")
    equalized = eq_tilt(samples, sample_rate, intensity)
    return compressor(equalized, sample_rate, threshold=-24.0 - 8.0 * intensity, ratio=1.0 + 4.0 * intensity)


def analyze_audio(samples: np.ndarray, sample_rate: int, intensity: float, target_dbfs: float) -> dict[str, float]:
    if not 0 <= intensity <= 1:
        raise ValueError("intensity must be between 0 and 1")
    equalized = eq_tilt(samples, sample_rate, intensity)
    compressed = compressor(equalized, sample_rate, threshold=-24.0 - 8.0 * intensity, ratio=1.0 + 4.0 * intensity)
    return {
        "input_loudness": measure_loudness(samples),
        "gain_reduction": max(0.0, measure_loudness(equalized) - measure_loudness(compressed)),
        "target": target_dbfs,
    }
