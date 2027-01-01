"""Decisions land on the named findings only; an unknown id is refused before anything changes."""

from typing import TYPE_CHECKING

import pytest
from hypothesis import given
from hypothesis import strategies as st
from radaway_core.report.domain import Decision, Status
from radaway_core.report.errors import UnknownFindingError
from radaway_core.report.services import decide_findings, record_final_reading, record_section
from radaway_testkit.reports import READING, create_finding, create_report

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.report.domain import Report

DECLINED = Decision(status=Status.DECLINED, note='the user said no')
UNKNOWN_IDS = st.from_regex(r'X[0-9]{1,3}', fullmatch=True)


def create_identifiers(count: int) -> Sequence[str]:
    return tuple(f'J{number}' for number in range(count))


def create_pending_report(identifiers: Sequence[str]) -> Report:
    findings = map(create_finding, identifiers)
    return create_report(findings=tuple(findings))


class TestDecideFindings:
    identifiers = st.integers(min_value=1, max_value=6).map(create_identifiers)

    @given(identifiers=identifiers, data=st.data())
    def test_exactly_the_named_findings_change(
        self, identifiers: Sequence[str], data: st.DataObject
    ) -> None:
        chosen = data.draw(st.frozensets(st.sampled_from(identifiers)))
        report = create_pending_report(identifiers)
        decided = decide_findings(report, chosen, DECLINED)
        wrong = {
            finding.identifier
            for finding in decided.findings
            if (finding.status is Status.DECLINED) != (finding.identifier in chosen)
        }
        assert not wrong

    @given(identifiers=identifiers)
    def test_the_users_words_are_kept(self, identifiers: Sequence[str]) -> None:
        report = create_pending_report(identifiers)
        decided = decide_findings(report, frozenset(identifiers), DECLINED)
        notes = {finding.decision.note for finding in decided.findings}
        assert notes == {DECLINED.note}

    @given(unknown=UNKNOWN_IDS)
    def test_an_unknown_id_is_refused_by_name(self, unknown: str) -> None:
        report = create_report(findings=(create_finding('J1'),))
        with pytest.raises(UnknownFindingError, match=unknown):
            decide_findings(report, frozenset({'J1', unknown}), DECLINED)


class TestRecording:
    report = create_report()

    def test_a_section_is_stored_trimmed(self) -> None:
        recorded = record_section(self.report, 'plan', '\n  the plan  \n')
        assert recorded.sections['plan'] == 'the plan'

    def test_a_final_reading_keeps_the_earlier_ones(self) -> None:
        reread = record_final_reading(self.report, READING, ('J1',))
        [residue] = reread.residue
        assert set(reread.readings) == {'before', 'final'}
        assert residue == 'J1'
