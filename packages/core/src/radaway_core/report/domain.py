"""A report: what was found, the fallout of the code it sits in, and what was decided."""

from collections.abc import Sequence
from enum import StrEnum, auto

import msgspec

from radaway_core.checks.taxonomy import Principle, Reach

FIRST_LINE = 1
FINAL_READING = 'final'
NO_FUNCTION = ''
NO_WEIGHT = 0
MODULE_LEVEL = 'module level'
TEST_SEPARATOR = ':'
NEW_STATE = 'new'
CHANGED_STATE = 'changed'
EXISTING_STATE = 'existing'
UNTESTED_GAP = 'no direct test'
STALE_TESTS_GAP = 'its tests did not change'
NO_GAP = ''
NO_TEXT = ''


class Status(StrEnum):
    PENDING = auto()
    FIXED = auto()
    DECLINED = auto()
    DEFERRED = auto()
    BLOCKED = auto()
    LEFT = auto()


class Owner(StrEnum):
    YOURS = auto()
    NEIGHBOURHOOD = auto()
    PACKAGE = auto()


class ReportKind(StrEnum):
    JUDGEMENT = auto()
    SURVEY = auto()
    RULE = auto()
    LINTER = auto()


MEASURED_KINDS = frozenset((ReportKind.JUDGEMENT, ReportKind.SURVEY))


class ReadingSummary(msgspec.Struct, frozen=True, kw_only=True):
    dose: float
    sickness: str
    weight: int
    findings: int
    code_lines: int


class Enclosure(msgspec.Struct, frozen=True, kw_only=True):
    function: str = NO_FUNCTION
    weight: int = NO_WEIGHT
    direct_tests: int = NO_WEIGHT

    @property
    def label(self) -> str:
        return self.function or MODULE_LEVEL


class Decision(msgspec.Struct, frozen=True, kw_only=True):
    status: Status = Status.PENDING
    note: str = ''
    gate: str = ''


class Finding(msgspec.Struct, frozen=True, kw_only=True):
    kind: str
    file: str
    summary: str
    identifier: str = ''
    line: int = FIRST_LINE
    weight: int = NO_WEIGHT
    note: str = ''
    owner: Owner = Owner.YOURS
    excerpt: str = ''
    enclosure: Enclosure = msgspec.field(default_factory=Enclosure)
    decision: Decision = msgspec.field(default_factory=Decision)
    principle: Principle | None = None
    reach: Reach | None = None

    @property
    def place(self) -> str:
        return f'{self.file}:{self.line}'

    @property
    def status(self) -> Status:
        return self.decision.status

    def apply_decision(self, decision: Decision) -> Finding:
        return msgspec.structs.replace(self, decision=decision)


def read_test_module(test: str) -> str:
    module, _, _ = test.partition(TEST_SEPARATOR)
    return module


class FunctionWeight(msgspec.Struct, frozen=True, kw_only=True):
    function: str
    file: str
    line: int
    lines: int
    direct_tests: int
    reachable_tests: int
    test_lines: int
    support_lines: int
    weight: int
    tests: Sequence[str] = ()
    changed: bool = False
    new: bool = False
    tests_changed: bool = False

    @property
    def last_line(self) -> int:
        return self.line + self.lines - 1

    @property
    def is_untested(self) -> bool:
        return not self.direct_tests

    @property
    def state(self) -> str:
        if self.new:
            return NEW_STATE

        return CHANGED_STATE if self.changed else EXISTING_STATE

    @property
    def gap(self) -> str:
        if self.is_untested:
            return UNTESTED_GAP

        moved = self.changed or self.new
        return STALE_TESTS_GAP if moved and not self.tests_changed else NO_GAP

    def check_encloses(self, file: str, line: int) -> bool:
        return self.file == file and self.line <= line <= self.last_line

    def check_tests_touched(self, modules: set[str]) -> bool:
        tested = set(map(read_test_module, self.tests))
        return not modules.isdisjoint(tested)


class Revision(msgspec.Struct, frozen=True, kw_only=True):
    repo: str
    base: str = ''
    head: str = ''
    branch: str = ''


class Report(msgspec.Struct, frozen=True, kw_only=True):
    kind: ReportKind
    created: str
    revision: Revision
    package: str = ''
    tests: str = ''
    files: Sequence[str] = ()
    readings: dict[str, ReadingSummary] = msgspec.field(default_factory=dict)
    findings: Sequence[Finding] = ()
    functions: Sequence[FunctionWeight] = ()
    sections: dict[str, str] = msgspec.field(default_factory=dict)
    required: Sequence[str] = ()
    residue: Sequence[str] = ()

    @property
    def is_measured(self) -> bool:
        return self.kind in MEASURED_KINDS

    @property
    def is_judgement(self) -> bool:
        return self.kind is ReportKind.JUDGEMENT

    @property
    def is_survey(self) -> bool:
        return self.kind is ReportKind.SURVEY

    @property
    def is_rule(self) -> bool:
        return self.kind is ReportKind.RULE

    @property
    def is_linter(self) -> bool:
        return self.kind is ReportKind.LINTER

    @property
    def title(self) -> str:
        if self.is_judgement:
            return 'Radiation therapy'

        if self.is_survey:
            return 'Treatment plan survey'

        return self.kind.capitalize()

    @property
    def has_measured_fixes(self) -> bool:
        return self.is_measured and bool(self.list_with_status(Status.FIXED))

    def list_with_status(self, status: Status) -> Sequence[Finding]:
        return tuple(finding for finding in self.findings if finding.status is status)

    def list_missing_sections(self) -> Sequence[str]:
        return tuple(name for name in self.required if not self.sections.get(name, NO_TEXT))
