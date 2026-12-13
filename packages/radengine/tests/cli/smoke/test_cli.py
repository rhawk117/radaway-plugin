"""The detect command line: listing detectors and printing a detection report."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_core.cli import EXIT_OK
from radaway_radengine import main
from radaway_radengine.detectors import DetectionReport, Limits, build_suite

if TYPE_CHECKING:
    from pathlib import Path


class TestDetectCommand:
    @pytest.fixture
    def relational(self, repository_root: Path) -> Path:
        return repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack', 'relational')

    def test_every_detector_is_listed(self, capsys: pytest.CaptureFixture[str]) -> None:
        suite = build_suite(Limits())
        code = main(('--list-detectors',))
        listed = set(capsys.readouterr().out.split())
        assert code == EXIT_OK
        assert listed == set(suite.detector_names)

    def test_only_narrows_the_report_to_one_detector(
        self, relational: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        shop = str(relational.joinpath('shop'))
        tests = str(relational.joinpath('tests'))
        main((shop, tests, '--only', 'data-clumps'))
        report = msgspec.json.decode(capsys.readouterr().out, type=DetectionReport)
        assert set(report.counts) == {'data-clumps'}
