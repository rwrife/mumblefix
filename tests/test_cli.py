from click.testing import CliRunner

from mumblefix import __version__
from mumblefix.cli import cli


def test_version_and_hello() -> None:
    runner = CliRunner()

    version = runner.invoke(cli, ["--version"])
    assert version.exit_code == 0
    assert __version__ in version.output

    hello = runner.invoke(cli, ["hello"])
    assert hello.exit_code == 0
    assert "Welcome to mumblefix" in hello.output
