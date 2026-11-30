"""Shared audio processing chain for file and live inputs."""

import numpy as np

from mumblefix.core.commercial_guard import CommercialBlastGuard
from mumblefix.core.dsp import compressor, eq_tilt, limiter
from mumblefix.core.loudness import gain_for_target, measure_loudness
from mumblefix.core.vad import VoiceActivityDetector


def process_audio(
    samples: np.ndarray,
    sample_rate: int,
    intensity: float,
    target_dbfs: float = -24.0,
    vad: bool = False,
    detector: VoiceActivityDetector | None = None,
    commercial_guard: CommercialBlastGuard | None = None,
    bypass_preview: bool = False,
) -> np.ndarray:
    if vad:
        processed = process_with_vad(samples, sample_rate, intensity, detector)
    else:
        processed = process_compressed(samples, sample_rate, intensity)
    normalized = processed * gain_for_target(processed, target_dbfs)
    if commercial_guard is not None:
        normalized = process_with_commercial_guard(normalized, sample_rate, commercial_guard)
    output = limiter(normalized)
    return level_matched_bypass(samples, output) if bypass_preview else output


def level_matched_bypass(samples: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Return unprocessed audio RMS-matched to a processed reference block."""
    audio = np.asarray(samples, dtype=np.float32)
    processed = np.asarray(reference, dtype=np.float32)
    if audio.shape != processed.shape:
        raise ValueError("bypass audio and reference must have matching shapes")
    matched = audio * gain_for_target(audio, measure_loudness(processed))
    return limiter(matched)


def process_with_vad(
    samples: np.ndarray, sample_rate: int, intensity: float, detector: VoiceActivityDetector | None = None
) -> np.ndarray:
    audio = np.asarray(samples, dtype=np.float32)
    vad = detector or VoiceActivityDetector(sample_rate)
    frame_length = max(1, round(sample_rate * 0.03))
    output = np.empty_like(audio)
    for start in range(0, audio.shape[0], frame_length):
        end = min(start + frame_length, audio.shape[0])
        block = audio[start:end]
        speech = vad.process(block, flush=end == audio.shape[0])
        output[start:end] = process_live_block(block, sample_rate, intensity, speech_present=speech)
    return output


def process_with_commercial_guard(
    samples: np.ndarray, sample_rate: int, guard: CommercialBlastGuard, block_seconds: float = 0.1
) -> np.ndarray:
    audio = np.asarray(samples, dtype=np.float32)
    block_length = max(1, round(sample_rate * block_seconds))
    output = np.empty_like(audio)
    for start in range(0, audio.shape[0], block_length):
        end = min(start + block_length, audio.shape[0])
        output[start:end] = guard.process_block(audio[start:end], sample_rate)
    return output


def process_live_block(samples: np.ndarray, sample_rate: int, intensity: float, speech_present: bool = False) -> np.ndarray:
    """Apply the shared EQ, compression, and peak-limiting chain to one live block."""
    if not 0 <= intensity <= 1:
        raise ValueError("intensity must be between 0 and 1")
    equalized = eq_tilt(samples, sample_rate, intensity)
    compression_intensity = 0.0 if speech_present else intensity
    compressed = compressor(
        equalized,
        sample_rate,
        threshold=-24.0 - 8.0 * compression_intensity,
        ratio=1.0 + 4.0 * compression_intensity,
    )
    return limiter(compressed)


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
