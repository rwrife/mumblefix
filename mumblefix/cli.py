"""Command-line interface for mumblefix."""

import click
from pathlib import Path

from mumblefix import __version__
from mumblefix.core.presets import PRESET_INTENSITIES, resolve_intensity
from mumblefix.io.decode import decode_audio
from mumblefix.io.encode import encode_wav
from mumblefix.io.stream import list_devices, run_live
from mumblefix.processor import process_audio


class FileOrCommandGroup(click.Group):
    def resolve_command(self, ctx: click.Context, args: list[str]) -> tuple[str | None, click.Command | None, list[str]]:
        if args and args[0] not in self.commands and not args[0].startswith("-"):
            args.insert(0, "process")
        return super().resolve_command(ctx, args)


@click.group(cls=FileOrCommandGroup)
@click.version_option(version=__version__)
def cli() -> None:
    """Make quiet dialogue easier to hear."""


@cli.command()
def hello() -> None:
    """Print a friendly welcome."""
    click.echo("Welcome to mumblefix — turn down the explosions, turn up the mumbling.")


@cli.command()
@click.argument("input_path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("-o", "--output", "output_path", required=True, type=click.Path(dir_okay=False, path_type=Path))
@click.option("--preset", type=click.Choice(tuple(PRESET_INTENSITIES)), default="tv", show_default=True)
@click.option("--intensity", type=click.FloatRange(0, 1))
def process(input_path: Path, output_path: Path, preset: str, intensity: float | None) -> None:
    """Process an audio file and write a WAV output."""
    if output_path.suffix.lower() != ".wav":
        raise click.BadParameter("output must have a .wav extension", param_hint="--output")
    if input_path.resolve() == output_path.resolve():
        raise click.BadParameter("output must not overwrite the input file", param_hint="--output")

    try:
        samples, sample_rate = decode_audio(input_path)
        processed = process_audio(samples, sample_rate, resolve_intensity(preset, intensity))
        encode_wav(output_path, processed, sample_rate)
    except (OSError, RuntimeError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    click.echo(f"Wrote processed audio to {output_path}")


@cli.command("devices")
def show_devices() -> None:
    """List available output and monitor devices for live mode."""
    click.echo("\n".join(list_devices()))


@cli.command()
@click.option("--preset", type=click.Choice(tuple(PRESET_INTENSITIES)), default="tv", show_default=True)
@click.option("--intensity", type=click.FloatRange(0, 1))
@click.option("--output-device", help="Output device name; defaults to the system default speaker.")
@click.option("--blocksize", type=click.IntRange(128, 8192), default=512, show_default=True)
def live(preset: str, intensity: float | None, output_device: str | None, blocksize: int) -> None:
    """Process the system output in real time."""
    try:
        run_live(preset, intensity, output_device, blocksize)
    except (OSError, RuntimeError, ValueError) as error:
        raise click.ClickException(str(error)) from error
