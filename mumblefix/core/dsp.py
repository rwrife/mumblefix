"""Block-based speech-focused audio processing."""

import math

import numpy as np
from scipy import signal


def _audio_block(block: np.ndarray) -> np.ndarray:
    audio = np.asarray(block, dtype=np.float32)
    if audio.ndim not in (1, 2) or audio.shape[0] == 0:
        raise ValueError("audio must be a non-empty mono or multi-channel block")
    if not np.isfinite(audio).all():
        raise ValueError("audio must contain only finite samples")
    return audio


def eq_tilt(block: np.ndarray, sr: int, amount: float) -> np.ndarray:
    """Lift dialogue presence and gently reduce low-mid energy."""
    audio = _audio_block(block)
    if sr < 8000:
        raise ValueError("sample rate must be at least 8000 Hz")
    if not math.isfinite(amount) or not 0 <= amount <= 1:
        raise ValueError("amount must be between 0 and 1")

    presence = signal.butter(2, (1200, min(4000, sr * 0.45)), btype="bandpass", fs=sr, output="sos")
    low_mid = signal.butter(2, (180, min(600, sr * 0.4)), btype="bandpass", fs=sr, output="sos")
    clear = signal.sosfilt(presence, audio, axis=0)
    body = signal.sosfilt(low_mid, audio, axis=0)
    result = audio + amount * (0.65 * clear - 0.18 * body)
    return np.asarray(result, dtype=np.float32)


def compressor(
    block: np.ndarray,
    sr: int,
    threshold: float = -24.0,
    ratio: float = 3.0,
    attack: float = 0.01,
    release: float = 0.15,
) -> np.ndarray:
    """Apply linked-channel peak compression to a mono or multi-channel block."""
    audio = _audio_block(block)
    if sr <= 0 or not math.isfinite(threshold):
        raise ValueError("sample rate must be positive and threshold must be finite")
    if not math.isfinite(ratio) or ratio < 1:
        raise ValueError("ratio must be finite and at least 1")
    if not math.isfinite(attack) or not math.isfinite(release) or attack <= 0 or release <= 0:
        raise ValueError("attack and release must be positive and finite")

    peak = np.max(np.abs(audio), axis=1) if audio.ndim == 2 else np.abs(audio)
    coefficients = np.where(
        np.diff(peak, prepend=peak[0]) > 0,
        math.exp(-1.0 / (sr * attack)),
        math.exp(-1.0 / (sr * release)),
    )
    envelope = np.empty_like(peak)
    envelope[0] = peak[0]
    for index in range(1, peak.size):
        envelope[index] = coefficients[index] * envelope[index - 1] + (1 - coefficients[index]) * peak[index]

    level_db = 20 * np.log10(np.maximum(envelope, 1e-8))
    reduction_db = np.maximum(0, (level_db - threshold) * (1 - 1 / ratio))
    gain = np.power(10, -reduction_db / 20, dtype=np.float32)
    if audio.ndim == 2:
        gain = gain[:, np.newaxis]
    return np.asarray(audio * gain, dtype=np.float32)


def limiter(block: np.ndarray, ceiling: float = 0.98) -> np.ndarray:
    """Apply a sample-peak ceiling without changing the block shape."""
    audio = _audio_block(block)
    if not math.isfinite(ceiling) or not 0 < ceiling <= 1:
        raise ValueError("ceiling must be greater than 0 and at most 1")
    return np.asarray(np.clip(audio, -ceiling, ceiling), dtype=np.float32)
