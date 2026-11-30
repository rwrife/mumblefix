"""Decode audio files to float32 samples."""

import shutil
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


def decode_audio(path: Path) -> tuple[np.ndarray, int]:
    """Read WAV directly, or decode another supported container with ffmpeg."""
    if path.suffix.lower() in {".wav", ".wave"}:
        samples, sample_rate = sf.read(path, dtype="float32", always_2d=False)
    else:
        ffmpeg = shutil.which("ffmpeg")
        if ffmpeg is None:
            raise RuntimeError("ffmpeg is required to decode this file; install ffmpeg and add it to PATH")
        result = subprocess.run(
            [
                ffmpeg,
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(path),
                "-map",
                "0:a:0",
                "-f",
                "f32le",
                "-acodec",
                "pcm_f32le",
                "-ar",
                "48000",
                "-ac",
                "2",
                "pipe:1",
            ],
            capture_output=True,
            check=False,
        )
        if result.returncode:
            message = result.stderr.decode("utf-8", errors="replace").strip()
            raise ValueError(f"ffmpeg could not decode {path.name}: {message or 'unknown error'}")
        samples = np.frombuffer(result.stdout, dtype="<f4").reshape(-1, 2).copy()
        sample_rate = 48000

    if samples.size == 0:
        raise ValueError(f"no audio samples found in {path}")
    if not np.isfinite(samples).all():
        raise ValueError(f"audio in {path} contains invalid samples")
    return np.asarray(samples, dtype=np.float32), int(sample_rate)
