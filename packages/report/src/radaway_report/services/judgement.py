"""A judgement of a change: who owns each source, and the fallout of every function it touched."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import msgspec

from radaway_report.domain import Owner, ReportKind
from radaway_report.services.baseline import SourceKey, read_baseline, read_source_key
from radaway_report.services.compose import assign_identifiers, rank_owned, start_report
from radaway_report.services.evidence import build_finding, gather_evidence
from radaway_report.services.instruments import summarize_reading

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_dosimeter.domain import Source

    from radaway_report.domain import Finding, FunctionWeight, Report
    from radaway_report.repository import LineSpan
    from radaway_report.services.baseline import Baseline
    from radaway_report.services.evidence import Evidence
    from radaway_report.services.subject import Subject

CORRECTNESS_SECTION = 'correctness'
JUDGEMENT_PREFIX = 'J'
BEFORE_READING = 'before'
AFTER_READING = 'after'


@dataclass(frozen=True, slots=True, kw_only=True)
class Change:
    files: Sequence[str] = ()
    hunks: dict[str, Sequence[LineSpan]] = field(default_factory=dict)

    def check_touched(self, file: str, first: int, last: int) -> bool:
        return any(span.check_covers(first, last) for span in self.hunks.get(file, ()))

    def check_function_touched(self, weight: FunctionWeight) -> bool:
        return self.check_touched(weight.file, weight.line, weight.last_line)


@dataclass(frozen=True, slots=True, kw_only=True)
class Judgement:
    change: Change
    baseline: Baseline
    evidence: Evidence

    def classify_owner(self, source: Source) -> Owner:
        key = read_source_key(source, self.evidence.subject.repository.root)
        touched = self.change.check_touched(key.file, source.line, source.line)
        return Owner.YOURS if touched or key not in self.baseline.sources else Owner.NEIGHBOURHOOD

    def build_owned_finding(self, source: Source) -> Finding:
        placement = self.evidence.place_source(source)
        return build_finding(source, placement, self.classify_owner(source))

    def list_findings(self) -> Sequence[Finding]:
        drafts = map(self.build_owned_finding, self.evidence.reading.items)
        ranked = sorted(drafts, key=rank_owned)
        return assign_identifiers(ranked, JUDGEMENT_PREFIX)

    def mark_function(self, weight: FunctionWeight, modules: set[str]) -> FunctionWeight:
        return msgspec.structs.replace(
            weight,
            changed=self.change.check_function_touched(weight),
            new=self.baseline.check_new(weight),
            tests_changed=weight.check_tests_touched(modules),
        )

    def list_functions(self) -> Sequence[FunctionWeight]:
        modules = self.evidence.subject.list_test_modules(self.change.files)
        marked = tuple(self.mark_function(weight, modules) for weight in self.evidence.weights)
        return tuple(weight for weight in marked if weight.changed or weight.new)

    def build_report(self) -> Report:
        report = start_report(self.evidence.subject, ReportKind.JUDGEMENT, (CORRECTNESS_SECTION,))
        after = summarize_reading(self.evidence.reading)
        before = self.baseline.reading
        readings = (
            {BEFORE_READING: before, AFTER_READING: after}
            if before is not None
            else {AFTER_READING: after}
        )
        return msgspec.structs.replace(
            report,
            files=self.change.files,
            readings=readings,
            findings=self.list_findings(),
            functions=self.list_functions(),
        )


def build_judgement(subject: Subject) -> Report:
    files = subject.repository.list_changed(subject.base, subject.scopes)
    if not files:
        return start_report(subject, ReportKind.JUDGEMENT, ())

    change = Change(files=files, hunks=subject.repository.read_hunks(subject.base, files))
    judgement = Judgement(
        change=change,
        baseline=read_baseline(subject, files),
        evidence=gather_evidence(subject, files),
    )
    return judgement.build_report()


def build_finding_key(finding: Finding) -> SourceKey:
    return SourceKey(kind=finding.kind, file=finding.file, summary=finding.summary)


def list_residue(report: Report, sources: Sequence[Source]) -> Sequence[str]:
    root = Path(report.revision.repo)
    remaining = {read_source_key(source, root) for source in sources}
    return tuple(
        finding.identifier for finding in report.findings if build_finding_key(finding) in remaining
    )
