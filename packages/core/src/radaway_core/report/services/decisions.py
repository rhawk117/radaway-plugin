"""Moves a report forward: decisions on findings, recorded sections, readings and residue."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec

from radaway_core.report.domain import FINAL_READING
from radaway_core.report.errors import UnknownFindingError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.report.domain import Decision, Finding, ReadingSummary, Report


@dataclass(frozen=True, slots=True, kw_only=True)
class Ruling:
    decision: Decision
    identifiers: frozenset[str] = frozenset()

    def apply_to(self, finding: Finding) -> Finding:
        if finding.identifier not in self.identifiers:
            return finding
        return finding.apply_decision(self.decision)


def decide_findings(report: Report, identifiers: frozenset[str], decision: Decision) -> Report:
    known = {finding.identifier for finding in report.findings}
    if unknown := identifiers.difference(known):
        raise UnknownFindingError(identifiers=sorted(unknown))

    ruling = Ruling(decision=decision, identifiers=identifiers)
    decided = tuple(map(ruling.apply_to, report.findings))
    return msgspec.structs.replace(report, findings=decided)


def record_section(report: Report, name: str, text: str) -> Report:
    sections = {**report.sections, name: text.strip()}
    return msgspec.structs.replace(report, sections=sections)


def record_final_reading(report: Report, reading: ReadingSummary, residue: Sequence[str]) -> Report:
    readings = {**report.readings, FINAL_READING: reading}
    return msgspec.structs.replace(report, readings=readings, residue=residue)
