"""Runs the command that proves a fix before the fix may be recorded."""

import shlex
import subprocess
from typing import TYPE_CHECKING

from radaway_core.util import check_exit_succeeded

from radaway_report.errors import GateFailedError, GateMissingError

if TYPE_CHECKING:
    from pathlib import Path

GATE_OUTPUT_LIMIT = 2000


def run_gate(gate: str, root: Path) -> None:
    if not gate:
        raise GateMissingError

    command = shlex.split(gate)
    finished = subprocess.run(command, cwd=root, capture_output=True, text=True, check=False)  # noqa: S603  the gate is the command the user approved as proof of this fix, run without a shell
    if not check_exit_succeeded(finished.returncode):
        output = (finished.stdout + finished.stderr)[-GATE_OUTPUT_LIMIT:]
        raise GateFailedError(code=finished.returncode, output=output)
