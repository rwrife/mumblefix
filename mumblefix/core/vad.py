"""Lightweight WebRTC voice-activity detection for audio blocks."""

from fractions import Fraction

import numpy as np
from scipy.signal import resample_poly


SUPPORTED_SAMPLE_RATES = (8000, 16000, 32000, 48000)


class VoiceActivityDetector:
    def __init__(self, sample_rate: int, aggressiveness: int = 2, backend=None) -> None:
        if sample_rate <= 0:
            raise ValueError("sample rate must be positive")
        if not 0 <= aggressiveness <= 3:
            raise ValueError("VAD aggressiveness must be between 0 and 3")
        try:
            if backend is None:
                import webrtcvad

                backend = webrtcvad.Vad(aggressiveness)
        except ImportError as error:
            raise RuntimeError("install webrtcvad-wheels to use speech detection") from error

        self.sample_rate = sample_rate
        self.vad_rate = sample_rate if sample_rate in SUPPORTED_SAMPLE_RATES else 48000
        ratio = Fraction(self.vad_rate, sample_rate)
        self.resample_up, self.resample_down = ratio.numerator, ratio.denominator
        self.frame_samples = self.vad_rate * 30 // 1000
        self.backend = backend
        self.pending = np.empty(0, dtype=np.float32)
        self.hangover_frames = 0

    def process(self, block: np.ndarray, flush: bool = False) -> bool:
        audio = np.asarray(block, dtype=np.float32)
        if audio.ndim == 2:
            audio = audio.mean(axis=1)
        if audio.ndim != 1 or not np.isfinite(audio).all():
            raise ValueError("VAD input must be finite mono or multi-channel audio")
        if self.resample_up != self.resample_down:
            audio = resample_poly(audio, self.resample_up, self.resample_down).astype(np.float32)
        self.pending = np.concatenate((self.pending, audio))
        active = False
        while self.pending.size >= self.frame_samples:
            frame = self.pending[: self.frame_samples]
            self.pending = self.pending[self.frame_samples :]
            active = self._classify(frame) or active
        if flush and self.pending.size:
            frame = np.pad(self.pending, (0, self.frame_samples - self.pending.size))
            self.pending = np.empty(0, dtype=np.float32)
            active = self._classify(frame) or active
        return active or self.hangover_frames > 0

    def _classify(self, frame: np.ndarray) -> bool:
        pcm = np.clip(np.rint(frame * 32767), -32768, 32767).astype("<i2").tobytes()
        detected = self.backend.is_speech(pcm, self.vad_rate)
        if detected:
            self.hangover_frames = 3
        elif self.hangover_frames:
            self.hangover_frames -= 1
        return detected
