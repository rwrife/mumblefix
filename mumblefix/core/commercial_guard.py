"""Detect and soften sudden increases in short-term loudness."""

import math
from collections import deque
from statistics import median

import numpy as np

from mumblefix.core.loudness import measure_loudness


class CommercialBlastGuard:
    def __init__(self, sensitivity: float = 1.0, fade_seconds: float = 1.5, max_reduction_db: float = 12.0) -> None:
        if not math.isfinite(sensitivity) or not 0.5 <= sensitivity <= 2:
            raise ValueError("commercial sensitivity must be between 0.5 and 2")
        if not math.isfinite(fade_seconds) or fade_seconds <= 0:
            raise ValueError("fade duration must be positive and finite")
        if not math.isfinite(max_reduction_db) or max_reduction_db <= 0:
            raise ValueError("maximum reduction must be positive and finite")
        self.sensitivity = sensitivity
        self.fade_seconds = fade_seconds
        self.max_reduction_db = max_reduction_db
        self.history: deque[float] = deque()
        self.reduction_db = 0.0

    def process_block(self, block: np.ndarray, sample_rate: int) -> np.ndarray:
        audio = np.asarray(block, dtype=np.float32)
        if audio.ndim not in (1, 2) or audio.shape[0] == 0:
            raise ValueError("audio must be a non-empty mono or multi-channel block")
        if sample_rate <= 0:
            raise ValueError("sample rate must be positive")

        duration = audio.shape[0] / sample_rate
        history_length = max(3, round(1.0 / duration))
        if self.history.maxlen != history_length:
            self.history = deque(self.history, maxlen=history_length)

        loudness = measure_loudness(audio)
        if len(self.history) >= 3:
            jump_db = loudness - median(self.history)
            threshold_db = 6.0 / self.sensitivity
            if jump_db >= threshold_db:
                target_reduction = min(
                    self.max_reduction_db,
                    3.0 * self.sensitivity + (jump_db - threshold_db) * 0.75,
                )
                self.reduction_db = max(self.reduction_db, target_reduction)
            else:
                self.reduction_db *= math.exp(-duration / self.fade_seconds)

        self.history.append(loudness)
        gain = 10 ** (-self.reduction_db / 20)
        return np.asarray(audio * gain, dtype=np.float32)
