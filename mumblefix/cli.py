"""Command-line interface for mumblefix."""

import click

from mumblefix import __version__


@click.group()
@click.version_option(version=__version__)
def cli() -> None:
    """Make quiet dialogue easier to hear."""


@cli.command()
def hello() -> None:
    """Print a friendly welcome."""
    click.echo("Welcome to mumblefix — turn down the explosions, turn up the mumbling.")
