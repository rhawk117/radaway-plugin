"""Every detector fires on the relational fixture and carries a weight and a note."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.detectors import Limits, build_suite
from radaway_core.checks.pack.store import open_rule_pack
from radaway_core.source import load_corpus

if TYPE_CHECKING:
    from radaway_core.checks.detectors import DetectionReport, DetectorSuite
    from radaway_core.checks.pack.domain import Weights

    from tests.plugin.pack.paths import PackPaths

DETECTOR_FIXTURES = ('smells', 'relational/shop', 'relational/tests')


class TestDetectors:
    @pytest.fixture
    def suite(self) -> DetectorSuite:
        return build_suite(Limits())

    @pytest.fixture
    def weights(self) -> Weights:
        return open_rule_pack().load_weights()

    @pytest.fixture
    def report(self, suite: DetectorSuite, pack_paths: PackPaths) -> DetectionReport:
        roots = [pack_paths.locate_fixture(name) for name in DETECTOR_FIXTURES]
        return suite.build_report(load_corpus(roots))

    def test_every_detector_fires_on_the_fixtures(self, report: DetectionReport) -> None:
        silent = {name for name, count in report.counts.items() if not count}
        assert not silent

    def test_every_detector_has_a_weight(self, suite: DetectorSuite, weights: Weights) -> None:
        assert not set(suite.detector_names).difference(weights.detector)

    def test_every_detector_has_a_note(self, suite: DetectorSuite, weights: Weights) -> None:
        assert not set(suite.detector_names).difference(weights.note)

    def test_no_fixture_file_was_skipped(self, report: DetectionReport) -> None:
        assert not report.skipped
