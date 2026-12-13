"""A reading turned into findings: each source placed in its function, with excerpt and note."""

import operator
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from radaway_report.domain import Decision, Enclosure, Finding, FunctionWeight, Owner, Status
from radaway_report.services.subject import relate_path

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_dosimeter.domain import Reading, Source
    from radaway_fallout.weighing import Weight

    from radaway_report.services.subject import Subject

EXCERPT_BEFORE = 2
EXCERPT_AFTER = 2
SPAN_ORDER = operator.attrgetter('lines')


def mark_excerpt_line(number: int, text: str, line: int) -> str:
    marker = '>' if number == line else ' '
    return f'{marker} {number:4d} | {text}'


def read_excerpt(path: Path, line: int) -> str:
    lines = path.read_text(encoding='utf-8').splitlines()
    first = max(line - 1 - EXCERPT_BEFORE, 0)
    window = lines[first : line + EXCERPT_AFTER]
    numbered = enumerate(window, first + 1)
    return '\n'.join(mark_excerpt_line(number, text, line) for number, text in numbered)


def convert_weight(weight: Weight, file: str) -> FunctionWeight:
    return FunctionWeight(
        function=weight.function,
        file=file,
        line=weight.line,
        lines=weight.lines,
        direct_tests=weight.direct_tests,
        reachable_tests=weight.reachable_tests,
        test_lines=weight.test_lines,
        support_lines=weight.support_lines,
        weight=weight.weight,
        tests=weight.tests,
    )


def describe_enclosure(enclosing: FunctionWeight | None) -> Enclosure:
    if enclosing is None:
        return Enclosure()

    return Enclosure(
        function=enclosing.function,
        weight=enclosing.weight,
        direct_tests=enclosing.direct_tests,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Placement:
    file: str
    note: str
    excerpt: str
    enclosure: Enclosure


def build_finding(source: Source, placement: Placement, owner: Owner) -> Finding:
    status = Status.PENDING if owner is Owner.YOURS else Status.LEFT
    return Finding(
        kind=source.kind,
        file=placement.file,
        line=source.line,
        weight=source.weight,
        summary=source.summary,
        principle=source.principle,
        reach=source.reach,
        note=placement.note,
        owner=owner,
        excerpt=placement.excerpt,
        enclosure=placement.enclosure,
        decision=Decision(status=status),
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Evidence:
    subject: Subject
    reading: Reading
    weights: Sequence[FunctionWeight] = ()
    notes: dict[str, str] = field(default_factory=dict)

    def locate_function(self, file: str, line: int) -> FunctionWeight | None:
        enclosing = tuple(weight for weight in self.weights if weight.check_encloses(file, line))
        return min(enclosing, key=SPAN_ORDER, default=None)

    def place_source(self, source: Source) -> Placement:
        located = Path(source.file)
        file = relate_path(located, self.subject.repository.root)
        enclosing = self.locate_function(file, source.line)
        return Placement(
            file=file,
            note=self.notes.get(source.kind, ''),
            excerpt=read_excerpt(located, source.line),
            enclosure=describe_enclosure(enclosing),
        )


def select_code(files: Sequence[str], tests: str) -> Sequence[str]:
    prefix = f'{tests}/'
    return tuple(file for file in files if not file.startswith(prefix))


def weigh_code(subject: Subject, files: Sequence[str]) -> Sequence[FunctionWeight]:
    code = select_code(files, subject.tests_scope)
    if files and not code:
        return ()

    found = tuple(subject.build_scope(code).weigh_functions())
    related = (subject.relate_weight(weight.file) for weight in found)
    return tuple(map(convert_weight, found, related, strict=True))


def gather_evidence(subject: Subject, files: Sequence[str]) -> Evidence:
    scope = subject.build_scope(files)
    return Evidence(
        subject=subject,
        reading=scope.take_reading(subject.scanner),
        weights=weigh_code(subject, files),
        notes=subject.load_notes(),
    )
