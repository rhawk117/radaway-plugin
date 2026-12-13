"""The pack obeys itself: radaway's own code has no rule hits and no detector findings."""

import itertools
from typing import TYPE_CHECKING

import pytest
from radaway_astgrep import RuleScanner
from radaway_radengine.corpus import load_corpus
from radaway_radengine.detectors import Limits, build_suite

if TYPE_CHECKING:
    from radaway_radengine.detectors import DetectionReport

    from tests.plugin.pack.paths import PackPaths


TEST_RULES = 'test-'


@pytest.mark.agents
class TestPackObeysItself:
    @pytest.fixture
    def report(self, pack_paths: PackPaths) -> DetectionReport:
        corpus = load_corpus(pack_paths.source_roots)
        return build_suite(Limits()).build_report(corpus)

    def test_own_code_has_no_rule_hits(self, pack_paths: PackPaths) -> None:
        hits = RuleScanner().scan(pack_paths.source_roots)
        assert not {f'{hit.rule_id} {hit.file}:{hit.line}' for hit in hits}

    def test_own_tests_obey_the_test_rules(self, pack_paths: PackPaths) -> None:
        hits = RuleScanner().scan(pack_paths.test_roots)
        tested = (hit for hit in hits if hit.rule_id.startswith(TEST_RULES))
        assert not {f'{hit.rule_id} {hit.file}:{hit.line}' for hit in tested}

    def test_own_code_has_no_detector_findings(self, report: DetectionReport) -> None:
        findings = itertools.chain.from_iterable(report.findings.values())
        assert not {finding.summary for finding in findings}
