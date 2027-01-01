"""A fix is recorded only when its gate command passes in the repository."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.report.errors import GateFailedError, GateMissingError
from radaway_core.report.services import run_gate

if TYPE_CHECKING:
    from pathlib import Path


class TestRunGate:
    broken_gate = 'sh -c "echo broken; exit 3"'

    def test_a_passing_gate_is_silent(self, tmp_path: Path) -> None:
        run_gate('true', tmp_path)

    def test_a_missing_gate_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(GateMissingError):
            run_gate('', tmp_path)

    def test_a_failing_gate_reports_its_exit_code(self, tmp_path: Path) -> None:
        with pytest.raises(GateFailedError) as raised:
            run_gate(self.broken_gate, tmp_path)
        assert raised.value.code == 3

    def test_a_failing_gate_reports_its_output(self, tmp_path: Path) -> None:
        with pytest.raises(GateFailedError) as raised:
            run_gate(self.broken_gate, tmp_path)
        assert raised.value.output.strip() == 'broken'

    def test_the_gate_runs_in_the_repository(self, tmp_path: Path) -> None:
        tmp_path.joinpath('marker').touch()
        run_gate('test -f marker', tmp_path)
