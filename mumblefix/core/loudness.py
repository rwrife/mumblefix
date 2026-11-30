"""RMS-based loudness estimates and target-gain calculation."""

import math

import numpy as np

from mumblefix.core.dsp import _audio_block


def measure_loudness(block: np.ndarray) -> float:
    """Return an RMS loudness estimate in dBFS (not standards-compliant LUFS)."""
    audio = _audio_block(block)
    rms = float(np.sqrt(np.mean(np.square(audio, dtype=np.float64))))
    return 20 * math.log10(max(rms, 1e-8))


def gain_for_target(block: np.ndarray, target_dbfs: float = -24.0) -> float:
    """Return the linear gain needed to reach an RMS dBFS target."""
    if not math.isfinite(target_dbfs):
        raise ValueError("target must be finite")
    return 10 ** ((target_dbfs - measure_loudness(block)) / 20)
