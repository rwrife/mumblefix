import numpy as np
import soundfile as sf
from click.testing import CliRunner

from mumblefix.config import ConfigError, load_config
from mumblefix.cli import cli


def test_config_precedence_and_preset_cli(tmp_path) -> None:
    config_path = tmp_path / "mumblefix.toml"
    config_path.write_text(
        'default_device = "Headphones"\n'
        'default_preset = "night"\n'
        "default_intensity = 0.4\n"
        "target_dbfs = -22\n"
        "[presets.night]\n"
        "intensity = 0.9\n",
        encoding="utf-8",
    )

    config = load_config(config_path)

    assert config.default_device == "Headphones"
    assert config.intensity_for("night") == 0.9
    assert config.intensity_for("tv") == 0.4
    assert config.intensity_for("night", 0.2) == 0.2
    assert config.target_dbfs == -22


def test_invalid_config_is_reported(tmp_path) -> None:
    config_path = tmp_path / "mumblefix.toml"
    config_path.write_text("default_intensity = 2", encoding="utf-8")

    try:
        load_config(config_path)
    except ConfigError as error:
        assert "default_intensity" in str(error)
    else:
        raise AssertionError("invalid intensity should fail config loading")


def test_dry_run_reports_metrics_without_writing_output(tmp_path, monkeypatch) -> None:
    import mumblefix.cli as cli_module

    config_path = tmp_path / "mumblefix.toml"
    config_path.write_text("target_dbfs = -23", encoding="utf-8")
    monkeypatch.setattr(cli_module, "CONFIG_PATH", config_path)
    source = tmp_path / "input.wav"
    sf.write(source, np.full(16000, 0.1, dtype=np.float32), 16000)
    output = tmp_path / "should-not-exist.wav"

    result = CliRunner().invoke(cli, [str(source), "--dry-run", "-o", str(output)])

    assert result.exit_code == 0, result.output
    assert "Input loudness" in result.output
    assert "Estimated gain reduction" in result.output
    assert "Output target: -23.0 dBFS" in result.output
    assert not output.exists()
