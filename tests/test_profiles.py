import json
import threading
from types import SimpleNamespace

from click.testing import CliRunner

from mumblefix.cli import cli
from mumblefix.config import load_config
from mumblefix.io import active_app
from mumblefix.io.active_app import LiveProfileResolver
from mumblefix.io.stream import process_stream


def test_config_profiles_normalize_executable_names_and_list_mappings(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "mumblefix.toml"
    config_path.write_text(
        'default_intensity = 0.6\n'
        '[profiles."vlc.exe"]\n'
        'preset = "cinema"\n'
        'intensity = 0.2\n'
        '[profiles.firefox]\n'
        'preset = "night"\n',
        encoding="utf-8",
    )
    config = load_config(config_path)
    monkeypatch.setattr("mumblefix.cli.CONFIG_PATH", config_path)

    assert config.profile_for(["C:\\Program Files\\VLC\\vlc.exe"]) == ("cinema", 0.2)
    assert config.profile_for(["firefox"]) == ("night", 0.6)
    result = CliRunner().invoke(cli, ["profiles"])
    assert result.exit_code == 0
    assert "vlc.exe: preset=cinema, intensity=0.20" in result.output
    assert "firefox: preset=night, intensity=0.60" in result.output


def test_linux_active_audio_app_detection_reads_pulse_properties(monkeypatch) -> None:
    monkeypatch.setattr(active_app.shutil, "which", lambda _: "pactl")
    runner = lambda *args, **kwargs: SimpleNamespace(
        returncode=0,
        stderr="",
        stdout=json.dumps([{"properties": {"application.process.binary": "vlc", "application.name": "VLC"}}]),
    )

    assert active_app.detect_active_apps("linux", runner) == ["vlc", "VLC"]


def test_profile_resolver_refreshes_and_live_stream_falls_back_to_default(monkeypatch) -> None:
    from mumblefix.config import AppConfig, AudioProfile

    config = AppConfig(profiles={"vlc": AudioProfile("cinema", 0.2)})
    apps = iter([["vlc"], []])
    times = iter([1.0, 1.5, 2.1])
    monkeypatch.setattr("mumblefix.io.active_app.time.monotonic", lambda: next(times))
    resolver = LiveProfileResolver(config, detector=lambda: next(apps))

    assert resolver() == ("cinema", 0.2)
    assert resolver() == ("cinema", 0.2)
    assert resolver() is None


def test_live_stream_uses_profile_and_then_default(monkeypatch) -> None:
    import mumblefix.io.stream as stream

    stop = threading.Event()
    times = iter([10.0, 12.0])
    monkeypatch.setattr(stream.time, "monotonic", lambda: next(times))
    seen_intensities = []

    class Recorder:
        def record(self, numframes):
            if seen_intensities:
                stop.set()
            return [[0.1, 0.1]] * numframes

    class Player:
        def play(self, block):
            pass

    monkeypatch.setattr(stream, "process_live_block", lambda block, sr, level, speech_present=False: seen_intensities.append(level) or block)
    profiles = iter([("cinema", 0.2), None])

    process_stream(
        Recorder(), Player(), 0.6, 48000, 128, stop,
        profile_resolver=lambda: next(profiles), default_preset="tv", vad_enabled=False,
    )

    assert seen_intensities == [0.2, 0.6]
