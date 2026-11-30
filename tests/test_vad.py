import numpy as np
from click.testing import CliRunner

from mumblefix.cli import cli
from mumblefix.core.vad import VoiceActivityDetector
from mumblefix.processor import process_live_block


class FixedVad:
    def __init__(self, speech: bool) -> None:
        self.speech = speech
        self.sample_rates = []

    def is_speech(self, frame: bytes, sample_rate: int) -> bool:
        self.sample_rates.append(sample_rate)
        return self.speech


def test_vad_resamples_unsupported_rates_and_buffers_complete_frames() -> None:
    backend = FixedVad(True)
    detector = VoiceActivityDetector(44100, backend=backend)

    result = detector.process(np.full(1323, 0.1, dtype=np.float32), flush=True)

    assert result
    assert backend.sample_rates == [48000]


def test_speech_blocks_are_preserved_while_effect_blocks_are_compressed() -> None:
    sample_rate = 16000
    time = np.arange(sample_rate // 4, dtype=np.float32) / sample_rate
    speech_clip = 0.5 * np.sin(2 * np.pi * 220 * time)
    effects_clip = 0.5 * np.sin(2 * np.pi * 220 * time)

    speech_output = process_live_block(speech_clip, sample_rate, 1, speech_present=True)
    effects_output = process_live_block(effects_clip, sample_rate, 1, speech_present=False)
    speech_ratio = np.sqrt(np.mean(speech_output**2)) / np.sqrt(np.mean(speech_clip**2))
    effects_ratio = np.sqrt(np.mean(effects_output**2)) / np.sqrt(np.mean(effects_clip**2))

    assert speech_ratio > 0.9
    assert effects_ratio < 0.7


def test_cli_exposes_vad_toggle_for_live_and_file_mode() -> None:
    runner = CliRunner()

    file_help = runner.invoke(cli, ["process", "--help"])
    live_help = runner.invoke(cli, ["live", "--help"])

    assert file_help.exit_code == 0
    assert live_help.exit_code == 0
    assert "--vad [on|off]" in file_help.output
    assert "--vad [on|off]" in live_help.output
