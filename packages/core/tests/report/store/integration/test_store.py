"""A report saves as JSON beside its Markdown and loads back unchanged."""

from typing import TYPE_CHECKING

import msgspec
import pytest
from radaway_core.report.errors import ReportMissingError
from radaway_core.report.store import load_report, locate_report, save_report
from radaway_testkit.reports import create_finding, create_report

if TYPE_CHECKING:
    from pathlib import Path


class TestReportStore:
    report = create_report(findings=(create_finding('J1'),))

    @pytest.fixture
    def target(self, tmp_path: Path) -> Path:
        target = tmp_path.joinpath('report.json')
        save_report(self.report, target)
        return target

    def test_a_saved_report_loads_back_unchanged(self, target: Path) -> None:
        loaded = msgspec.json.encode(load_report(target))
        assert loaded == msgspec.json.encode(self.report)

    def test_the_markdown_is_written_beside_it(self, target: Path) -> None:
        assert (
            target.with_suffix('.md').read_text(encoding='utf-8').startswith('# Radiation therapy')
        )

    def test_a_folder_locates_its_report(self, target: Path) -> None:
        assert locate_report(target.parent) == target

    def test_a_missing_report_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(ReportMissingError):
            load_report(tmp_path.joinpath('nothing.json'))
