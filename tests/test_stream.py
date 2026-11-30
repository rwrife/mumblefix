import threading

import numpy as np

from mumblefix.io.stream import process_stream


class OneBlockRecorder:
    def __init__(self, stop: threading.Event) -> None:
        self.stop = stop

    def record(self, numframes: int) -> np.ndarray:
        self.stop.set()
        return np.full((numframes, 2), 0.1, dtype=np.float32)


class CapturePlayer:
    def __init__(self) -> None:
        self.blocks = []

    def play(self, block: np.ndarray) -> None:
        self.blocks.append(block)


def test_stream_processes_and_writes_captured_block() -> None:
    stop = threading.Event()
    player = CapturePlayer()

    process_stream(OneBlockRecorder(stop), player, 0.5, 48000, 256, stop)

    assert len(player.blocks) == 1
    assert player.blocks[0].shape == (256, 2)
    assert np.isfinite(player.blocks[0]).all()


def test_stream_reads_live_intensity_provider_for_each_block(monkeypatch) -> None:
    stop = threading.Event()
    player = CapturePlayer()
    intensities = iter((0.25, 0.75))
    processed_levels = []

    class TwoBlockRecorder:
        def __init__(self) -> None:
            self.blocks_read = 0

        def record(self, numframes: int) -> np.ndarray:
            self.blocks_read += 1
            if self.blocks_read == 2:
                stop.set()
            return np.full((numframes, 2), 0.1, dtype=np.float32)

    def process_block(samples, sample_rate, intensity, speech_present=False):
        processed_levels.append(intensity)
        return samples

    monkeypatch.setattr("mumblefix.io.stream.process_live_block", process_block)
    process_stream(
        TwoBlockRecorder(),
        player,
        lambda: next(intensities),
        48000,
        256,
        stop,
    )

    assert processed_levels == [0.25, 0.75]
