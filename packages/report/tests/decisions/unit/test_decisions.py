"""Decisions land on the named findings only; an unknown id is refused before anything changes."""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from radaway_report.domain import Decision, Status
from radaway_report.errors import UnknownFindingError
from radaway_report.services import decide_findings, record_final_reading, record_section
from radaway_testkit.reports import READING, create_finding, create_report

DECLINED = Decision(status=Status.DECLINED, note='the user said no')
UNKNOWN_IDS = st.from_regex(r'X[0-9]{1,3}', fullmatch=True)


def number_findings(count: int) -> tuple[str, ...]:
    return tuple(f'J{number}' for number in range(1, count + 1))


class TestDecideFindings:
    @given(identifiers=st.integers(min_value=1, max_value=6).map(number_findings), data=st.data())
    def test_exactly_the_named_findings_change(
        self, identifiers: tuple[str, ...], data: st.DataObject
    ) -> None:
        chosen = data.draw(st.frozensets(st.sampled_from(identifiers)))
        report = create_report(findings=tuple(map(create_finding, identifiers)))
        decided = decide_findings(report, chosen, DECLINED)
        wrong = {
            finding.identifier
            for finding in decided.findings
            if (finding.status is Status.DECLINED) != (finding.identifier in chosen)
        }
        assert not wrong

    @given(identifiers=st.integers(min_value=1, max_value=6).map(number_findings))
    def test_the_users_words_are_kept(self, identifiers: tuple[str, ...]) -> None:
        report = create_report(findings=tuple(map(create_finding, identifiers)))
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
