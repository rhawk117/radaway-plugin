"""The detect command line: listing detectors and printing a detection report."""

import json
from typing import TYPE_CHECKING

import pytest
from radaway_core.cli import EXIT_OK
from radaway_radengine import main
from radaway_radengine.detectors import Limits, build_suite

if TYPE_CHECKING:
    from pathlib import Path


class TestDetectCommand:
    @pytest.fixture
    def relational(self, repository_root: Path) -> Path:
        return repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack', 'relational')

    def test_every_detector_is_listed(self, capsys: pytest.CaptureFixture[str]) -> None:
        code = main(['--list-detectors'])
        listed = set(capsys.readouterr().out.split())
        assert code == EXIT_OK
        assert listed == set(build_suite(Limits()).detector_names)

    def test_only_narrows_the_report_to_one_detector(
        self, relational: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        main([
            str(relational.joinpath('shop')),
            str(relational.joinpath('tests')),
            '--only',
            'data-clumps',
        ])
        assert set(json.loads(capsys.readouterr().out)['counts']) == {'data-clumps'}
