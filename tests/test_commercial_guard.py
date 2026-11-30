import numpy as np
from click.testing import CliRunner

from mumblefix.cli import cli
from mumblefix.core.commercial_guard import CommercialBlastGuard


def test_guard_tames_quiet_to_loud_step_then_fades_back() -> None:
    sample_rate = 16000
    time = np.arange(sample_rate // 10, dtype=np.float32) / sample_rate
    quiet = 0.03 * np.sin(2 * np.pi * 440 * time)
    loud = 0.8 * np.sin(2 * np.pi * 440 * time)
    guard = CommercialBlastGuard(sensitivity=1)

    for _ in range(10):
        guard.process_block(quiet, sample_rate)
    tamed = guard.process_block(loud, sample_rate)
    for _ in range(60):
        recovered = guard.process_block(loud, sample_rate)

    assert np.sqrt(np.mean(tamed**2)) < np.sqrt(np.mean(loud**2)) * 0.5
    assert np.sqrt(np.mean(recovered**2)) > np.sqrt(np.mean(loud**2)) * 0.9


def test_sensitivity_and_guard_cli_options_are_validated() -> None:
    with np.testing.assert_raises(ValueError):
        CommercialBlastGuard(sensitivity=3)

    result = CliRunner().invoke(cli, ["live", "--help"])

    assert result.exit_code == 0
    assert "--commercial-guard [on|off]" in result.output
    assert "--commercial-sensitivity" in result.output
