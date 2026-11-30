import numpy as np
from click.testing import CliRunner

from mumblefix.cli import cli
from mumblefix.core.bypass import BypassControl
from mumblefix.processor import level_matched_bypass, process_audio


def test_bypass_control_toggles_state() -> None:
    bypass = BypassControl()

    assert not bypass.enabled
    assert bypass.toggle()
    assert bypass.enabled
    bypass.set_enabled(False)
    assert not bypass.enabled


def test_file_bypass_preview_matches_processed_loudness() -> None:
    sample_rate = 16000
    time = np.arange(sample_rate, dtype=np.float32) / sample_rate
    samples = 0.05 * np.sin(2 * np.pi * 440 * time)

    processed = process_audio(samples, sample_rate, 0.7)
    bypassed = process_audio(samples, sample_rate, 0.7, bypass_preview=True)

    processed_rms = np.sqrt(np.mean(processed**2))
    bypassed_rms = np.sqrt(np.mean(bypassed**2))
    assert np.isclose(bypassed_rms, processed_rms, rtol=0.02)


def test_cli_exposes_file_and_live_bypass_options() -> None:
    runner = CliRunner()

    process_help = runner.invoke(cli, ["process", "--help"])
    live_help = runner.invoke(cli, ["live", "--help"])

    assert process_help.exit_code == 0
    assert "--bypass-preview" in process_help.output
    assert live_help.exit_code == 0
    assert "--bypass" in live_help.output


def test_level_matched_bypass_keeps_raw_waveform_and_matches_reference() -> None:
    samples = np.full((128, 2), 0.1, dtype=np.float32)
    reference = np.full_like(samples, -0.2)

    bypassed = level_matched_bypass(samples, reference)

    assert np.all(bypassed > 0)
    assert np.isclose(np.sqrt(np.mean(bypassed**2)), 0.2, rtol=0.02)
