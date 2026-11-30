import numpy as np
import soundfile as sf
from click.testing import CliRunner

from mumblefix.cli import cli


def test_cli_processes_wav_and_reduces_loudness_gap(tmp_path) -> None:
    sample_rate = 16000
    time = np.arange(sample_rate, dtype=np.float32) / sample_rate
    speech = 0.025 * np.sin(2 * np.pi * 220 * time[: sample_rate // 2])
    effects = 0.8 * np.sin(2 * np.pi * 1800 * time[: sample_rate // 2])
    samples = np.concatenate((speech, effects))
    source = tmp_path / "sample.wav"
    output = tmp_path / "processed.wav"
    sf.write(source, samples, sample_rate)

    result = CliRunner().invoke(cli, [str(source), "-o", str(output), "--preset", "night", "--vad", "off"])

    assert result.exit_code == 0, result.output
    processed, output_rate = sf.read(output, dtype="float32")
    assert output_rate == sample_rate
    original_gap = 20 * np.log10(np.sqrt(np.mean(effects**2)) / np.sqrt(np.mean(speech**2)))
    processed_gap = 20 * np.log10(
        np.sqrt(np.mean(processed[sample_rate // 2 :] ** 2)) / np.sqrt(np.mean(processed[: sample_rate // 2] ** 2))
    )
    assert processed_gap < original_gap


def test_file_cli_rejects_output_overwriting_source(tmp_path) -> None:
    source = tmp_path / "sample.wav"
    sf.write(source, np.zeros(100, dtype=np.float32), 16000)

    result = CliRunner().invoke(cli, [str(source), "-o", str(source)])

    assert result.exit_code != 0
    assert "must not overwrite" in result.output
