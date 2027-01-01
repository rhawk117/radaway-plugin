"""Reports and findings built by hand, so a test names only what it is about."""

from typing import TYPE_CHECKING

from radaway_core.report.domain import (
    Decision,
    Enclosure,
    Finding,
    ReadingSummary,
    Report,
    ReportKind,
    Revision,
    Status,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

READING = ReadingSummary(dose=2.0, sickness='moderate', weight=40, findings=10, code_lines=1000)
REVISION = Revision(repo='/repo', base='abc1234', head='def5678', branch='main')
ENCLOSURE = Enclosure(function='pkg.a:load', weight=9, direct_tests=1)


def create_finding(identifier: str, status: Status = Status.PENDING, gate: str = '') -> Finding:
    return Finding(
        identifier=identifier,
        kind='flow-failure-as-none',
        file='pkg/a.py',
        line=3,
        weight=3,
        summary='Failure turned into None.',
        note='Let it raise.',
        excerpt='>    3 | return None',
        enclosure=ENCLOSURE,
        decision=Decision(status=status, gate=gate),
    )


def create_report(
    kind: ReportKind = ReportKind.JUDGEMENT,
    *,
    findings: Sequence[Finding] = (),
    sections: Mapping[str, str] | None = None,
) -> Report:
    return Report(
        kind=kind,
        created='2026-12-12T00:00:00Z',
        revision=REVISION,
        package='pkg',
        tests='tests',
        files=('pkg/a.py',),
        readings={'before': READING},
        findings=findings,
        sections=dict(sections or {}),
        required=('correctness',),
    )
