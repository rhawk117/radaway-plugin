"""The pack obeys itself: radaway's own code and tests have no rule hits and no findings."""

import itertools
from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.detectors import Limits, build_suite
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.source import load_corpus

if TYPE_CHECKING:
    from radaway_core.checks.detectors import DetectionReport

    from tests.plugin.pack.paths import PackPaths


@pytest.mark.agents
class TestPackObeysItself:
    @pytest.fixture
    def scanner(self) -> RuleScanner:
        return RuleScanner()

    @pytest.fixture
    def report(self, pack_paths: PackPaths) -> DetectionReport:
        corpus = load_corpus(pack_paths.every_root)
        return build_suite(Limits()).build_report(corpus)

    def test_own_code_has_no_rule_hits(self, scanner: RuleScanner, pack_paths: PackPaths) -> None:
        hits = scanner.scan(pack_paths.every_root)
        assert not {f'{hit.rule_id} {hit.file}:{hit.line}' for hit in hits}

    def test_own_code_has_no_detector_findings(self, report: DetectionReport) -> None:
        findings = itertools.chain.from_iterable(report.findings.values())
        assert not {finding.summary for finding in findings}

    def test_every_own_file_is_read(self, report: DetectionReport) -> None:
        assert not report.skipped
