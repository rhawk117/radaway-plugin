"""The Markdown shows what each kind of report needs, and flags undecided items at the top."""

from radaway_report.domain import ReportKind
from radaway_report.writers import MISSING, render_report
from radaway_testkit.reports import create_finding, create_report


class TestRenderReport:
    def test_a_judgement_is_titled_and_lists_its_findings(self) -> None:
        text = render_report(create_report(findings=[create_finding('J1')]))
        assert text.startswith('# Radiation therapy: main')
        assert '### J1 · flow-failure-as-none' in text

    def test_pending_items_are_announced(self) -> None:
        text = render_report(create_report(findings=[create_finding('J1')]))
        assert '**1 item(s) await a decision.**' in text

    def test_an_empty_required_section_says_so(self) -> None:
        assert MISSING in render_report(create_report())

    def test_a_custom_rule_shows_only_its_sections(self) -> None:
        text = render_report(
            create_report(ReportKind.RULE, sections={'smell': 'window / rot / fix'})
        )
        assert '## Smell' in text
        assert '## Findings' not in text

    def test_a_linter_report_lists_instructions(self) -> None:
        text = render_report(create_report(ReportKind.LINTER, findings=[create_finding('I1')]))
        assert '## Instructions' in text
