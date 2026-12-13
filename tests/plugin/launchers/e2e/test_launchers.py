"""Every launcher in bin/ starts its package from outside the repository, through uv."""

import json
from typing import TYPE_CHECKING

import pytest
from radaway_testkit.children import ChildRunner
from radaway_testkit.ledger import HAND_WEIGHED

if TYPE_CHECKING:
    from pathlib import Path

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


class TestLaunchers:
    @pytest.fixture
    def runner(self, tmp_path: Path) -> ChildRunner:
        return ChildRunner(cwd=tmp_path)

    def test_every_launcher_prints_its_help(
        self, runner: ChildRunner, repository_root: Path
    ) -> None:
        launchers = {name: repository_root.joinpath('bin', name) for name in LAUNCHERS}
        finished = {name: runner.run(str(path), '--help') for name, path in launchers.items()}
        broken = {name for name, run in finished.items() if run.code != 0 or USAGE not in run.out}
        assert not broken

    def test_fallout_through_the_launcher_weighs_the_ledger(
        self, runner: ChildRunner, repository_root: Path, pack_paths: PackPaths
    ) -> None:
        roots = [
            str(pack_paths.locate_fixture(name)) for name in ('fallout/ledger', 'fallout/tests')
        ]
        launcher = str(repository_root.joinpath('bin', 'radaway-fallout'))
        finished = runner.run(launcher, *roots, '--top', '0')

        weights = json.loads(finished.out)['weights']
        assert {weight['function']: weight['weight'] for weight in weights} == HAND_WEIGHED

    def test_an_unknown_command_is_a_usage_error(
        self, runner: ChildRunner, repository_root: Path
    ) -> None:
        finished = runner.run(str(repository_root.joinpath('bin', 'radaway-report')), 'bogus')

        assert finished.code == 2
        assert 'unknown command "bogus"' in finished.err
