"""Write processed audio as a WAV file."""

from pathlib import Path

import numpy as np
import soundfile as sf


def encode_wav(path: Path, samples: np.ndarray, sample_rate: int) -> None:
    sf.write(path, np.asarray(samples, dtype=np.float32), sample_rate, format="WAV", subtype="PCM_16")
