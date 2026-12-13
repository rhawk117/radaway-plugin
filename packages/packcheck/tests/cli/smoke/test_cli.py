"""The packcheck command line: noise against a limit, and rewriting the expected outputs."""

import filecmp
import shutil
from typing import TYPE_CHECKING

import pytest
from radaway_core.cli import EXIT_FAILED, EXIT_OK
from radaway_packcheck import main
from radaway_packcheck.fixtures import DETECTORS_FILE, FALLOUT_FILE, RULES_FILE

if TYPE_CHECKING:
    from pathlib import Path


class TestPackcheckCommand:
    @pytest.fixture
    def fixtures(self, repository_root: Path) -> Path:
        return repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack')

    def test_noise_under_the_limit_passes(
        self, fixtures: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = main(['noise', str(fixtures.joinpath('smells')), '--limit', '100000'])
        assert code == EXIT_OK
        assert capsys.readouterr().out.startswith('PASS noise ')

    def test_noise_over_the_limit_fails_for_one_rule(
        self, fixtures: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        argv = [
            'noise',
            str(fixtures.joinpath('smells')),
            '--rule',
            'flow-failure-as-none',
            '--limit',
            '0',
        ]
        code = main(argv)
        assert code == EXIT_FAILED
        assert capsys.readouterr().out.startswith('FAIL noise flow-failure-as-none:')

    def test_expect_rewrites_the_recorded_outputs_unchanged(
        self, fixtures: Path, tmp_path: Path
    ) -> None:
        copy = tmp_path.joinpath('pack')
        shutil.copytree(fixtures, copy)
        main(['expect', str(copy)])
        names = (RULES_FILE, DETECTORS_FILE, FALLOUT_FILE)
        _, mismatched, unreadable = filecmp.cmpfiles(copy, fixtures, names, shallow=False)
        assert not mismatched
        assert not unreadable
