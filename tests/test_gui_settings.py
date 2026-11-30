import pytest
from click.testing import CliRunner

from mumblefix.cli import cli
from mumblefix.gui.settings import Settings, load_settings, save_settings


def test_gui_settings_round_trip_and_default(tmp_path) -> None:
    path = tmp_path / "settings" / "gui.json"
    default = Settings(0.55, "tv")

    assert load_settings(path, default) == default
    saved = Settings(0.73, None)
    save_settings(path, saved)

    assert load_settings(path) == saved


@pytest.mark.parametrize("intensity", [-0.1, 1.1, float("nan"), True])
def test_gui_settings_reject_invalid_intensity(intensity) -> None:
    with pytest.raises(ValueError):
        Settings(intensity, None)


def test_list_devices_option_exits_after_displaying_devices(monkeypatch) -> None:
    import mumblefix.cli as cli_module

    monkeypatch.setattr(cli_module, "list_audio_devices", lambda: ["Output devices:", "  Headphones"])

    result = CliRunner().invoke(cli, ["--list-devices"])

    assert result.exit_code == 0
    assert "Headphones" in result.output


def test_presets_command_prints_effective_values(tmp_path, monkeypatch) -> None:
    import mumblefix.cli as cli_module

    config_path = tmp_path / "mumblefix.toml"
    config_path.write_text("default_intensity = 0.3", encoding="utf-8")
    monkeypatch.setattr(cli_module, "CONFIG_PATH", config_path)

    result = CliRunner().invoke(cli, ["presets"])

    assert result.exit_code == 0
    assert "tv: intensity=0.30" in result.output
