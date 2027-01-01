"""Opening a report: its identity in git, its kind and the sections it requires."""

import datetime as dt
from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec

from radaway_core.report.domain import Owner, Report

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.report.domain import Finding, ReportKind
    from radaway_core.report.repository import Repository
    from radaway_core.report.services.subject import Subject

HEAD_REVISION = 'HEAD'
MODULE_FALLOUT = 1
OWNER_POSITIONS = tuple(Owner)


@dataclass(frozen=True, slots=True, kw_only=True, order=True)
class FindingRank:
    owner_position: int = 0
    negated_value: float = 0.0
    negated_weight: int = 0
    file: str = ''
    line: int = 0


def measure_value(finding: Finding) -> float:
    return finding.weight / max(finding.enclosure.weight, MODULE_FALLOUT)


def rank_owned(finding: Finding) -> FindingRank:
    return FindingRank(
        owner_position=OWNER_POSITIONS.index(finding.owner),
        negated_weight=-finding.weight,
        file=finding.file,
        line=finding.line,
    )


def rank_valued(finding: Finding) -> FindingRank:
    return FindingRank(
        negated_value=-measure_value(finding),
        negated_weight=-finding.weight,
        file=finding.file,
        line=finding.line,
    )


def format_now() -> str:
    return dt.datetime.now(dt.UTC).strftime('%Y-%m-%dT%H:%M:%SZ')


def open_report(repository: Repository, kind: ReportKind, required: Sequence[str]) -> Report:
    revision = repository.read_revision(HEAD_REVISION)
    return Report(kind=kind, created=format_now(), revision=revision, required=tuple(required))


def start_report(subject: Subject, kind: ReportKind, required: Sequence[str]) -> Report:
    return Report(
        kind=kind,
        created=format_now(),
        revision=subject.repository.read_revision(subject.base),
        package=subject.package_scope,
        tests=subject.tests_scope,
        required=tuple(required),
    )


def assign_identifiers(findings: Sequence[Finding], prefix: str) -> Sequence[Finding]:
    numbered = enumerate(findings, 1)
    return tuple(
        msgspec.structs.replace(finding, identifier=f'{prefix}{number}')
        for number, finding in numbered
    )
