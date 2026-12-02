"""Command-line interface for mumblefix."""

import click
from pathlib import Path

from mumblefix import __version__
from mumblefix.core.bypass import BypassControl
from mumblefix.core.commercial_guard import CommercialBlastGuard
from mumblefix.core.presets import PRESET_INTENSITIES
from mumblefix.io.decode import decode_audio
from mumblefix.io.encode import encode_wav
from mumblefix.config import CONFIG_PATH, AppConfig, ConfigError, load_config
from mumblefix.io.stream import list_devices as list_audio_devices
from mumblefix.io.stream import run_live
from mumblefix.io.active_app import LiveProfileResolver
from mumblefix.processor import analyze_audio, process_audio


class FileOrCommandGroup(click.Group):
    def resolve_command(self, ctx: click.Context, args: list[str]) -> tuple[str | None, click.Command | None, list[str]]:
        if args and args[0] not in self.commands and not args[0].startswith("-"):
            args.insert(0, "process")
        return super().resolve_command(ctx, args)


@click.group(cls=FileOrCommandGroup, invoke_without_command=True)
@click.version_option(version=__version__)
@click.option("--list-devices", is_flag=True, is_eager=True, help="List available audio devices and exit.")
@click.pass_context
def cli(ctx: click.Context, list_devices: bool) -> None:
    """Make quiet dialogue easier to hear."""
    if list_devices:
        try:
            click.echo("\n".join(list_audio_devices()))
        except (OSError, RuntimeError) as error:
            raise click.ClickException(str(error)) from error
        ctx.exit()


def _load_config() -> AppConfig:
    try:
        return load_config(CONFIG_PATH)
    except (ConfigError, OSError) as error:
        raise click.ClickException(f"Invalid config at {CONFIG_PATH}: {error}") from error


@cli.command()
def hello() -> None:
    """Print a friendly welcome."""
    click.echo("Welcome to mumblefix — turn down the explosions, turn up the mumbling.")


@cli.command()
@click.argument("input_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-o", "--output", "output_path", type=click.Path(dir_okay=False, path_type=Path))
@click.option("--preset", type=click.Choice(tuple(PRESET_INTENSITIES)))
@click.option("--intensity", type=click.FloatRange(0, 1))
@click.option("--dry-run", is_flag=True, help="Analyze the input without writing an output file.")
@click.option("--vad", type=click.Choice(("on", "off")), help="Speech-aware compression; defaults on for night.")
@click.option("--commercial-guard", type=click.Choice(("on", "off")), default="off", show_default=True)
@click.option("--commercial-sensitivity", type=click.FloatRange(0.5, 2), default=1.0, show_default=True)
@click.option("--bypass-preview", is_flag=True, help="Write a level-matched unprocessed preview.")
def process(
    input_path: Path,
    output_path: Path | None,
    preset: str | None,
    intensity: float | None,
    dry_run: bool,
    vad: str | None,
    commercial_guard: str,
    commercial_sensitivity: float,
    bypass_preview: bool,
) -> None:
    """Process an audio file and write a WAV output."""
    config = _load_config()
    selected_preset = preset or config.default_preset
    selected_intensity = config.intensity_for(selected_preset, intensity)
    if not dry_run and output_path is None:
        raise click.UsageError("--output is required unless --dry-run is used")
    if output_path is not None:
        if output_path.suffix.lower() != ".wav":
            raise click.BadParameter("output must have a .wav extension", param_hint="--output")
        if input_path.resolve() == output_path.resolve():
            raise click.BadParameter("output must not overwrite the input file", param_hint="--output")

    try:
        samples, sample_rate = decode_audio(input_path)
        if dry_run:
            stats = analyze_audio(samples, sample_rate, selected_intensity, config.target_dbfs)
            click.echo(f"Input loudness (RMS estimate): {stats['input_loudness']:.1f} dBFS")
            click.echo(f"Estimated gain reduction: {stats['gain_reduction']:.1f} dB")
            click.echo(f"Output target: {stats['target']:.1f} dBFS")
            return
        assert output_path is not None
        use_vad = selected_preset == "night" if vad is None else vad == "on"
        guard = CommercialBlastGuard(commercial_sensitivity) if commercial_guard == "on" else None
        processed = process_audio(
            samples,
            sample_rate,
            selected_intensity,
            config.target_dbfs,
            use_vad,
            commercial_guard=guard,
            bypass_preview=bypass_preview,
        )
        encode_wav(output_path, processed, sample_rate)
    except (OSError, RuntimeError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    output_description = "level-matched bypass preview" if bypass_preview else "processed audio"
    click.echo(f"Wrote {output_description} to {output_path}")


@cli.command("devices")
def show_devices() -> None:
    """List available output and monitor devices for live mode."""
    try:
        click.echo("\n".join(list_audio_devices()))
    except (OSError, RuntimeError) as error:
        raise click.ClickException(str(error)) from error


@cli.command("presets")
def show_presets() -> None:
    """List configured presets and their effective parameters."""
    config = _load_config()
    for name in PRESET_INTENSITIES:
        click.echo(f"{name}: intensity={config.intensity_for(name):.2f}, target={config.target_dbfs:.1f} dBFS")


@cli.command("profiles")
def show_profiles() -> None:
    """List configured app-to-preset mappings."""
    config = _load_config()
    if not config.profiles:
        click.echo("No per-app profiles configured.")
        return
    for app_id, profile in sorted(config.profiles.items(), key=lambda item: item[0].casefold()):
        intensity = config.intensity_for(profile.preset, profile.intensity)
        click.echo(f"{app_id}: preset={profile.preset}, intensity={intensity:.2f}")


@cli.command()
@click.option("--preset", type=click.Choice(tuple(PRESET_INTENSITIES)))
@click.option("--intensity", type=click.FloatRange(0, 1))
@click.option("--vad", type=click.Choice(("on", "off")), help="Speech-aware compression; defaults on for night.")
@click.option("--commercial-guard", type=click.Choice(("on", "off")), default="off", show_default=True)
@click.option("--commercial-sensitivity", type=click.FloatRange(0.5, 2), default=1.0, show_default=True)
@click.option("--bypass", is_flag=True, help="Start in level-matched bypass mode.")
@click.option("--output-device", help="Output device name; defaults to the system default speaker.")
@click.option("--blocksize", type=click.IntRange(128, 8192), default=512, show_default=True)
def live(
    preset: str | None,
    intensity: float | None,
    vad: str | None,
    commercial_guard: str,
    commercial_sensitivity: float,
    bypass: bool,
    output_device: str | None,
    blocksize: int,
) -> None:
    """Process the system output in real time."""
    try:
        config = _load_config()
        selected_preset = preset or config.default_preset
        selected_intensity = config.intensity_for(selected_preset, intensity)
        profile_resolver = LiveProfileResolver(config) if config.profiles else None
        vad_enabled = None if vad is None else vad == "on"
        run_live(
            selected_preset,
            selected_intensity,
            output_device or config.default_device,
            blocksize,
            vad=vad_enabled,
            commercial_guard=commercial_guard == "on",
            commercial_sensitivity=commercial_sensitivity,
            profile_resolver=profile_resolver,
            bypass_control=BypassControl(bypass),
        )
    except (OSError, RuntimeError, ValueError) as error:
        raise click.ClickException(str(error)) from error
