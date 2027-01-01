"""The report steps: open a report of any kind, decide its findings, record a section, verify."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import msgspec
from cyclopts import Parameter
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.report.domain import (
    MEASURED_KINDS,
    Decision,
    Finding,
    ReportKind,
    Status,
)
from radaway_core.report.repository import HEAD_REVISION, open_repository
from radaway_core.report.schemas import InstructionItem
from radaway_core.report.services import (
    Subject,
    build_judgement,
    build_survey,
    decide_findings,
    list_residue,
    open_report,
    record_final_reading,
    record_section,
    run_gate,
    summarize_reading,
)
from radaway_core.report.store import create_report_folder, load_report, locate_report, save_report
from radaway_core.report.views import describe_state, print_state
from radaway_core.settings import load_configuration

from radaway_cli.app import ExitCode, Program, create_app
from radaway_cli.errors import SubjectMissingError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App
    from radaway_core.report.domain import Report
    from radaway_core.report.repository import Repository

PROGRAM = Program(name='report', help='Open, decide and verify a report in .radaway/.')

type RepositoryArgument = Annotated[Path, Parameter(help='the repository root')]
type ReportArgument = Annotated[Path, Parameter(help='the report folder or its report.json')]
type KindOption = Annotated[
    ReportKind,
    Parameter(help='judgement of a change, survey of a package, or decisions on a rule or linter'),
]
type PackageOption = Annotated[
    Path | None, Parameter(help='judgement and survey: the top-level package')
]
type TestsOption = Annotated[Path | None, Parameter(help='judgement and survey: its tests')]
type BaseOption = Annotated[str, Parameter(help='judgement: what the change is compared with')]
type TitleOption = Annotated[
    str, Parameter(help='names the report folder; the branch when left out')
]
type RequireOption = Annotated[
    tuple[str, ...], Parameter(help='sections to fill', consume_multiple=True)
]
type ItemsOption = Annotated[Path | None, Parameter(help='radaway instructions output to decide')]
type StatusOption = Annotated[Status, Parameter(help='what was decided')]
type NoteOption = Annotated[str, Parameter(help="the user's reason, in their words")]
type GateOption = Annotated[str, Parameter(help='for fixed: the command that proves it')]
type TextOption = Annotated[str, Parameter(help='the section text')]
type TextFileOption = Annotated[Path | None, Parameter(help='read the section text from this file')]
type SectionArgument = Annotated[str, Parameter(help='the section to write')]
type IdentifierArguments = Annotated[str, Parameter(help='finding ids to decide')]

ITEMS_DECODER = msgspec.json.Decoder(list[InstructionItem])


def publish_report(report: Report, target: Path) -> int:
    save_report(report, target)
    state = describe_state(report, target)
    print_state(state)
    return ExitCode.PASSED


def load_items(path: Path | None) -> Sequence[Finding]:
    if path is None:
        return ()

    items = ITEMS_DECODER.decode(path.read_bytes())
    return msgspec.convert(items, tuple[Finding, ...], from_attributes=True)


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class SubjectArguments:
    package: PackageOption = None
    tests: TestsOption = None
    base: BaseOption = HEAD_REVISION

    def build_subject(self, repository: Repository, kind: ReportKind) -> Subject:
        if self.package is None or self.tests is None:
            raise SubjectMissingError(kind=kind)

        configuration = load_configuration(repository.root)
        return Subject(
            repository=repository,
            scanner=RuleScanner(configuration=configuration),
            package=self.package.resolve(),
            tests=self.tests.resolve(),
            base=self.base,
        )


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class OpenArguments:
    kind: KindOption = ReportKind.JUDGEMENT
    title: TitleOption = ''
    require: RequireOption = ()
    items: ItemsOption = None

    def build_report(self, repository: Repository, arguments: SubjectArguments) -> Report:
        if self.kind not in MEASURED_KINDS:
            opened = open_report(repository, self.kind, self.require)
            return msgspec.structs.replace(opened, findings=load_items(self.items))

        subject = arguments.build_subject(repository, self.kind)
        build = build_survey if self.kind is ReportKind.SURVEY else build_judgement
        return build(subject)


@dataclass(slots=True, kw_only=True, frozen=True)
class OpenCommand:
    name: str = 'open'
    summary: str = 'Measure a change or a package, or list what a rule or linter has to settle.'

    def run(
        self,
        repository: RepositoryArgument,
        /,
        *,
        subject: SubjectArguments | None = None,
        arguments: OpenArguments | None = None,
    ) -> int:
        options = arguments or OpenArguments()
        opened = open_repository(repository)
        report = options.build_report(opened, subject or SubjectArguments())
        label = options.title or report.revision.branch
        return publish_report(report, create_report_folder(opened, report, label))


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class DecideArguments:
    status: StatusOption
    note: NoteOption = ''
    gate: GateOption = ''

    def build_decision(self) -> Decision:
        return msgspec.convert(self, Decision, from_attributes=True)


@dataclass(slots=True, kw_only=True, frozen=True)
class DecideCommand:
    name: str = 'decide'
    summary: str = 'Record decisions on findings by id; a fix must pass its --gate.'

    def run(
        self, report_path: ReportArgument, /, *ids: IdentifierArguments, arguments: DecideArguments
    ) -> int:
        target = locate_report(report_path)
        loaded = load_report(target)
        if arguments.status is Status.FIXED:
            run_gate(arguments.gate, Path(loaded.revision.repo))

        decided = decide_findings(loaded, frozenset(ids), arguments.build_decision())
        return publish_report(decided, target)


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class RecordArguments:
    text: TextOption = ''
    file: TextFileOption = None

    def read_text(self) -> str:
        return self.file.read_text(encoding='utf-8') if self.file is not None else self.text


@dataclass(slots=True, kw_only=True, frozen=True)
class RecordCommand:
    name: str = 'record'
    summary: str = 'Write a section the procedure requires, such as correctness or plan.'

    def run(
        self,
        report_path: ReportArgument,
        section: SectionArgument,
        /,
        *,
        arguments: RecordArguments | None = None,
    ) -> int:
        options = arguments or RecordArguments()
        target = locate_report(report_path)
        recorded = record_section(load_report(target), section, options.read_text())
        return publish_report(recorded, target)


def open_reported_subject(report: Report) -> Subject:
    root = Path(report.revision.repo)
    configuration = load_configuration(root)
    return Subject(
        repository=open_repository(root),
        scanner=RuleScanner(configuration=configuration),
        package=root.joinpath(report.package),
        tests=root.joinpath(report.tests),
        base=report.revision.base,
    )


def take_final_reading(report: Report) -> Report:
    subject = open_reported_subject(report)
    files = report.files if report.is_judgement else ()
    reading = subject.build_scope(files).take_reading(subject.scanner)
    residue = list_residue(report, reading.items)
    return record_final_reading(report, summarize_reading(reading), residue)


@dataclass(slots=True, kw_only=True, frozen=True)
class VerifyCommand:
    name: str = 'verify'
    summary: str = (
        'Read the fixed code again; exit 1 while anything is pending, empty, ungated or firing.'
    )

    def run(self, report_path: ReportArgument, /) -> int:
        target = locate_report(report_path)
        loaded = load_report(target)
        report = take_final_reading(loaded) if loaded.has_measured_fixes else loaded
        save_report(report, target)
        state = describe_state(report, target)
        print_state(state)
        return ExitCode.FAILED if state.problems else ExitCode.PASSED


def create_report_app() -> App:
    commands = (OpenCommand(), DecideCommand(), RecordCommand(), VerifyCommand())
    return create_app(PROGRAM, commands)
