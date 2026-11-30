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
