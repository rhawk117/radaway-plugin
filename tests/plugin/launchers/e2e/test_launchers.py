"""The launcher in bin/ starts the command line from outside the repository, through uv."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_cli.app import ExitCode
from radaway_cli.commands.check import CheckReport
from radaway_testkit.children import ChildRunner
from radaway_testkit.ledger import HAND_WEIGHED

if TYPE_CHECKING:
    from pathlib import Path

    from tests.plugin.pack.paths import PackPaths

USAGE = 'Usage: radaway '


class TestLauncher:
    @pytest.fixture
    def runner(self, tmp_path: Path) -> ChildRunner:
        return ChildRunner(cwd=tmp_path)

    @pytest.fixture
    def launcher(self, repository_root: Path) -> str:
        return str(repository_root.joinpath('bin', 'radaway'))

    def test_the_launcher_prints_its_help(self, runner: ChildRunner, launcher: str) -> None:
        finished = runner.run(launcher, '--help')
        assert finished.code == ExitCode.PASSED
        assert USAGE in finished.out

    def test_a_check_through_the_launcher_weighs_the_ledger(
        self, runner: ChildRunner, launcher: str, pack_paths: PackPaths
    ) -> None:
        ledger = str(pack_paths.locate_fixture('fallout/ledger'))
        tests = str(pack_paths.locate_fixture('fallout/tests'))
        finished = runner.run(launcher, 'check', ledger, tests, '--fallout', '--json', '--top', '0')

        fallout = msgspec.json.decode(finished.out, type=CheckReport).fallout
        assert fallout
        assert {weight.function: weight.weight for weight in fallout.weights} == HAND_WEIGHED

    def test_an_unknown_command_is_a_usage_error(self, runner: ChildRunner, launcher: str) -> None:
        finished = runner.run(launcher, 'report', 'bogus')

        assert finished.code == ExitCode.USAGE
        assert 'unknown command "bogus"' in finished.err
