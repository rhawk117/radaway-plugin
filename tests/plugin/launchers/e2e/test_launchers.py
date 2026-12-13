"""Every launcher in bin/ starts its package from outside the repository, through uv."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_core.cli import EXIT_OK, EXIT_USAGE
from radaway_fallout.weighing import FalloutReport
from radaway_testkit.children import ChildRunner
from radaway_testkit.ledger import HAND_WEIGHED

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_testkit.children import Finished

    from tests.plugin.pack.paths import PackPaths

LAUNCHERS = (
    'radaway-astgrep',
    'radaway-detect',
    'radaway-fallout',
    'radaway-hotspots',
    'radaway-instructions',
    'radaway-packcheck',
    'radaway-report',
    'radaway-dosimeter',
)
USAGE = 'Usage:'


def check_help_printed(finished: Finished) -> bool:
    return finished.code == EXIT_OK and USAGE in finished.out


class TestLaunchers:
    @pytest.fixture
    def runner(self, tmp_path: Path) -> ChildRunner:
        return ChildRunner(cwd=tmp_path)

    @pytest.fixture
    def binaries(self, repository_root: Path) -> Path:
        return repository_root.joinpath('bin')

    def request_help(self, runner: ChildRunner, launcher: Path) -> Finished:
        return runner.run(str(launcher), '--help')

    def test_every_launcher_prints_its_help(self, runner: ChildRunner, binaries: Path) -> None:
        finished = {name: self.request_help(runner, binaries.joinpath(name)) for name in LAUNCHERS}
        broken = {name for name, run in finished.items() if not check_help_printed(run)}
        assert not broken

    def test_fallout_through_the_launcher_weighs_the_ledger(
        self, runner: ChildRunner, binaries: Path, pack_paths: PackPaths
    ) -> None:
        launcher = str(binaries.joinpath('radaway-fallout'))
        ledger = str(pack_paths.locate_fixture('fallout/ledger'))
        tests = str(pack_paths.locate_fixture('fallout/tests'))
        finished = runner.run(launcher, ledger, tests, '--top', '0')

        report = msgspec.json.decode(finished.out, type=FalloutReport)
        assert {weight.function: weight.weight for weight in report.weights} == HAND_WEIGHED

    def test_an_unknown_command_is_a_usage_error(self, runner: ChildRunner, binaries: Path) -> None:
        launcher = str(binaries.joinpath('radaway-report'))
        finished = runner.run(launcher, 'bogus')

        assert finished.code == EXIT_USAGE
        assert 'unknown command "bogus"' in finished.err
