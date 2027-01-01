"""The Markdown shows what each kind of report needs, and flags undecided items at the top."""

import pytest
from radaway_core.report.domain import ReportKind
from radaway_core.report.writers import MISSING, render_report
from radaway_testkit.reports import create_finding, create_report


class TestRenderReport:
    @pytest.fixture
    def judgement(self) -> str:
        report = create_report(findings=(create_finding('J1'),))
        return render_report(report)

    def test_a_judgement_is_titled_after_its_branch(self, judgement: str) -> None:
        assert judgement.startswith('# Radiation therapy: main')

    def test_a_judgement_lists_its_findings(self, judgement: str) -> None:
        assert '### J1 · flow-failure-as-none' in judgement

    def test_pending_items_are_announced(self, judgement: str) -> None:
        assert '**1 item(s) await a decision.**' in judgement

    def test_an_empty_required_section_says_so(self) -> None:
        assert MISSING in render_report(create_report())

    def test_a_custom_rule_shows_only_its_sections(self) -> None:
        report = create_report(ReportKind.RULE, sections={'smell': 'window / rot / fix'})
        text = render_report(report)
        assert '## Smell' in text
        assert '## Findings' not in text

    def test_a_linter_report_lists_instructions(self) -> None:
        report = create_report(ReportKind.LINTER, findings=(create_finding('I1'),))
        assert '## Instructions' in render_report(report)
