import numpy as np

from mumblefix.core.dsp import compressor, eq_tilt, limiter
from mumblefix.core.loudness import gain_for_target, measure_loudness


def test_compressor_reduces_loud_burst() -> None:
    sr = 48000
    time = np.arange(sr, dtype=np.float32) / sr
    audio = np.concatenate((0.05 * np.sin(2 * np.pi * 440 * time[: sr // 2]), 0.8 * np.sin(2 * np.pi * 440 * time[: sr // 2])))

    processed = compressor(audio, sr, threshold=-20, ratio=4, attack=0.005, release=0.05)

    assert np.sqrt(np.mean(processed[sr * 3 // 4 :] ** 2)) < np.sqrt(np.mean(audio[sr * 3 // 4 :] ** 2)) * 0.6


def test_eq_lifts_presence_and_tames_low_mid() -> None:
    sr = 16000
    time = np.arange(sr, dtype=np.float32) / sr
    presence = np.sin(2 * np.pi * 2200 * time)
    low_mid = np.sin(2 * np.pi * 350 * time)

    lifted = eq_tilt(presence, sr, 1)
    tamed = eq_tilt(low_mid, sr, 1)

    assert np.sqrt(np.mean(lifted[1000:] ** 2)) > np.sqrt(np.mean(presence[1000:] ** 2))
    assert np.sqrt(np.mean(tamed[1000:] ** 2)) < np.sqrt(np.mean(low_mid[1000:] ** 2))


def test_limiter_and_loudness_helpers() -> None:
    audio = np.array([0.0, 0.5, -1.5], dtype=np.float32)
    limited = limiter(audio, 0.8)

    assert np.max(np.abs(limited)) <= 0.8
    assert np.isclose(measure_loudness(np.full(100, 0.1, dtype=np.float32)), -20)
    assert gain_for_target(np.full(100, 0.1, dtype=np.float32), -24) < 1
