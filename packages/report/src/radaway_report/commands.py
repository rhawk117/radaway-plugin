"""Each report command: build a judgement or survey, open a report, decide, record, verify."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import msgspec
from cyclopts import Parameter
from radaway_astgrep import RuleScanner
from radaway_core.cli import EXIT_FAILED, EXIT_OK
from radaway_core.settings import load_configuration

from radaway_report.domain import Decision, Finding, ReportKind, Status
from radaway_report.repository import open_repository
from radaway_report.schemas import InstructionItem
from radaway_report.services import (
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
from radaway_report.store import create_report_folder, load_report, locate_report, save_report
from radaway_report.views import describe_state, print_state

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_report.domain import Report
    from radaway_report.repository import Repository

INSTRUCTION_KIND = 'instruction'

type RepositoryArgument = Annotated[Path, Parameter(help='the repository root')]
type ReportArgument = Annotated[Path, Parameter(help='the report folder or its report.json')]
type PackageOption = Annotated[Path, Parameter(help='the top-level package')]
type TestsOption = Annotated[Path, Parameter(help='its tests directory')]
type BaseOption = Annotated[str, Parameter(help='what the change is judged against')]
type KindOption = Annotated[ReportKind, Parameter(help='the kind of report')]
type TitleOption = Annotated[str, Parameter(help='what this report is about')]
type RequireOption = Annotated[
    tuple[str, ...], Parameter(help='sections to fill', consume_multiple=True)
]
type ItemsOption = Annotated[Path | None, Parameter(help='radaway-instructions extract output')]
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
    return EXIT_OK


def convert_item(item: InstructionItem) -> Finding:
    scope = f'; applies to {item.apply_to}' if item.apply_to else ''
    return Finding(
        identifier=item.identifier,
        kind=INSTRUCTION_KIND,
        file=item.file,
        line=item.line,
        summary=item.text,
        note=f'under "{item.heading}"{scope}',
    )


def load_items(path: Path | None) -> Sequence[Finding]:
    if path is None:
        return ()

    items = ITEMS_DECODER.decode(path.read_bytes())
    return tuple(map(convert_item, items))


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class SubjectArguments:
    package: PackageOption
    tests: TestsOption
    base: BaseOption = 'HEAD'

    def build_subject(self, repository: Repository) -> Subject:
        configuration = load_configuration(repository.root)
        return Subject(
            repository=repository,
            scanner=RuleScanner(configuration=configuration),
            package=self.package.resolve(),
            tests=self.tests.resolve(),
            base=self.base,
        )


def rebuild_subject(report: Report) -> Subject:
    root = Path(report.revision.repo)
    package = root.joinpath(report.package)
    tests = root.joinpath(report.tests)
    arguments = SubjectArguments(package=package, tests=tests, base=report.revision.base)
    return arguments.build_subject(open_repository(root))


def publish_new(repository: Repository, report: Report) -> int:
    folder = create_report_folder(repository, report, report.revision.branch)
    return publish_report(report, folder)


@dataclass(slots=True, kw_only=True, frozen=True)
class JudgeCommand:
    name: str = 'judge'
    summary: str = 'judge the change against a base: findings, owners, fallout of touched functions'

    def run(self, repository: RepositoryArgument, /, arguments: SubjectArguments) -> int:
        subject = arguments.build_subject(open_repository(repository))
        return publish_new(subject.repository, build_judgement(subject))


@dataclass(slots=True, kw_only=True, frozen=True)
class SurveyCommand:
    name: str = 'survey'
    summary: str = 'rank every finding in a package by weight removed per unit of fallout'

    def run(self, repository: RepositoryArgument, /, arguments: SubjectArguments) -> int:
        subject = arguments.build_subject(open_repository(repository))
        return publish_new(subject.repository, build_survey(subject))


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class OpenArguments:
    kind: KindOption
    title: TitleOption
    require: RequireOption = ()
    items: ItemsOption = None

    def build_report(self, repository: Repository) -> Report:
        opened = open_report(repository, self.kind, self.require)
        return msgspec.structs.replace(opened, findings=load_items(self.items))


@dataclass(slots=True, kw_only=True, frozen=True)
class OpenCommand:
    name: str = 'open'
    summary: str = 'open a report with required sections and optional items to decide'

    def run(self, repository: RepositoryArgument, /, arguments: OpenArguments) -> int:
        opened = open_repository(repository)
        report = arguments.build_report(opened)
        return publish_report(report, create_report_folder(opened, report, arguments.title))


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class DecideArguments:
    status: StatusOption
    note: NoteOption = ''
    gate: GateOption = ''

    def build_decision(self) -> Decision:
        return Decision(status=self.status, note=self.note, gate=self.gate)


@dataclass(slots=True, kw_only=True, frozen=True)
class DecideCommand:
    name: str = 'decide'
    summary: str = 'record decisions on findings by id; a fix must pass its --gate'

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
    summary: str = 'write a section the procedure requires, such as correctness or plan'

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


@dataclass(slots=True, kw_only=True, frozen=True)
class RereadCommand:
    name: str = 'reread'
    summary: str = 'take the final dosimeter reading after fixes'

    def run(self, report_path: ReportArgument, /) -> int:
        target = locate_report(report_path)
        loaded = load_report(target)
        files = loaded.files if loaded.is_judgement else ()
        subject = rebuild_subject(loaded)
        reading = subject.build_scope(files).take_reading(subject.scanner)
        residue = list_residue(loaded, reading.items)
        reread = record_final_reading(loaded, summarize_reading(reading), residue)
        return publish_report(reread, target)


@dataclass(slots=True, kw_only=True, frozen=True)
class VerifyCommand:
    name: str = 'verify'
    summary: str = 'exit 1 while anything is pending, empty, unresolved, ungated or still firing'

    def run(self, report_path: ReportArgument, /) -> int:
        target = locate_report(report_path)
        loaded = load_report(target)
        save_report(loaded, target)
        state = describe_state(loaded, target)
        print_state(state)
        return EXIT_FAILED if state.problems else EXIT_OK


@dataclass(slots=True, kw_only=True, frozen=True)
class ShowCommand:
    name: str = 'show'
    summary: str = "print the report's state as JSON"

    def run(self, report_path: ReportArgument, /) -> int:
        target = locate_report(report_path)
        state = describe_state(load_report(target), target)
        print_state(state)
        return EXIT_OK
