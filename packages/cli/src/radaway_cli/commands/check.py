"""One run over the paths: every finding priced and graded, and the sections asked for."""

import itertools
import operator
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import msgspec
from cyclopts import Parameter, validators
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.checks.selection import open_checks
from radaway_core.measures.dosimeter.domain import Reading
from radaway_core.measures.dosimeter.scope import build_reading_scope
from radaway_core.measures.dosimeter.services import create_dosimeter
from radaway_core.measures.dosimeter.store import load_reading, save_reading
from radaway_core.measures.fallout import FalloutReport, build_fallout
from radaway_core.measures.history.domain import HistoryReport, RankingOptions
from radaway_core.measures.history.store import create_history_reader
from radaway_core.measures.noise import NoiseVerdict, measure_noise
from radaway_core.settings import find_repository_root, load_configuration
from radaway_core.source.files import PYTHON_SUFFIX
from radaway_core.util.encoding import format_json

from radaway_cli.app import ExitCode
from radaway_cli.errors import MissingPathError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from radaway_core.measures.dosimeter.services import Dosimeter

KIND_KEY = operator.attrgetter('kind')
EXISTING = validators.Path(exists=True)
AT_LEAST_NONE = validators.Number(gte=0)
AT_LEAST_ONE = validators.Number(gte=1)

type PathArguments = Annotated[
    Path,
    Parameter(help='packages, tests directories and files, judged together', validator=EXISTING),
]
type FilesOption = Annotated[
    tuple[Path, ...],
    Parameter(help='count only these files', consume_multiple=True, validator=EXISTING),
]
type OnlyOption = Annotated[
    tuple[str, ...], Parameter(help='run only these rules and detectors', consume_multiple=True)
]
type FalloutFlag = Annotated[
    bool, Parameter(help='weigh each function with the tests, fixtures and helpers it drags along')
]
type HistoryOption = Annotated[
    int | None,
    Parameter(
        help='rank what changed most, and together, over this many commits', validator=AT_LEAST_ONE
    ),
]
type NoiseOption = Annotated[
    float | None,
    Parameter(
        help='fail when a check fires more often than this per thousand lines',
        validator=AT_LEAST_NONE,
    ),
]
type TopOption = Annotated[
    int, Parameter(help='rows kept per list, 0 keeps all', validator=AT_LEAST_NONE)
]
type JsonFlag = Annotated[bool, Parameter(help='print JSON')]
type SaveOption = Annotated[Path | None, Parameter(help='write the whole reading as JSON here')]
type CompareOption = Annotated[
    Path | None, Parameter(help='an earlier saved reading', validator=EXISTING)
]
type ListFlag = Annotated[bool, Parameter(name='--list', help='name every check and exit')]


class CheckReport(msgspec.Struct, frozen=True, kw_only=True, omit_defaults=True):
    reading: Reading
    counts: dict[str, int] = msgspec.field(default_factory=dict)
    notes: dict[str, str] = msgspec.field(default_factory=dict)
    change: str = ''
    fallout: FalloutReport | None = None
    history: HistoryReport | None = None
    noise: Sequence[NoiseVerdict] = ()

    @property
    def exit_code(self) -> ExitCode:
        noisy = tuple(verdict for verdict in self.noise if not verdict.passed)
        return ExitCode.FAILED if noisy else ExitCode.PASSED

    def describe_sections(self) -> Iterator[str]:
        sections = filter(None, (self.fallout, self.history))
        described = (section.describe_lines() for section in sections)
        verdicts = (verdict.describe_line() for verdict in self.noise)
        return itertools.chain(itertools.chain.from_iterable(described), verdicts)

    def describe_lines(self, base: Path) -> Iterator[str]:
        yield from self.reading.describe_lines()
        if self.change:
            yield self.change

        yield from (f'skipped {path}: it does not parse' for path in self.reading.skipped)
        yield from (item.describe_line(base) for item in self.reading.items)
        yield from (f'note {name}: {note}' for name, note in self.notes.items())
        yield from self.describe_sections()


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class MeasureArguments:
    files: FilesOption = ()
    only: OnlyOption = ()
    fallout: FalloutFlag = False
    history: HistoryOption = None
    noise: NoiseOption = None

    def weigh_fallout(self, dosimeter: Dosimeter, top: int) -> FalloutReport | None:
        if not self.fallout:
            return None

        files = dosimeter.scope.name_files()
        weighed = build_fallout(dosimeter.corpus).build_report(files=files)
        return weighed.keep_top(top)

    def rank_history(self, start: Path, top: int) -> HistoryReport | None:
        if self.history is None:
            return None

        root = find_repository_root(start)
        history = create_history_reader(root, (PYTHON_SUFFIX,)).read_history(self.history)
        return history.build_report(RankingOptions(top=top))

    def judge_noise(self, reading: Reading) -> Sequence[NoiseVerdict]:
        return () if self.noise is None else measure_noise(reading, self.noise)


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class OutputArguments:
    top: TopOption = 20
    json: JsonFlag = False
    save: SaveOption = None
    compare: CompareOption = None
    list_checks: ListFlag = False

    def describe_change(self, reading: Reading) -> str:
        return '' if self.compare is None else reading.describe_change(load_reading(self.compare))

    def describe_report(self, report: CheckReport) -> str:
        if self.json:
            return format_json(report)

        lines = report.describe_lines(Path.cwd())
        return '\n'.join(lines)


def build_report(
    dosimeter: Dosimeter, measure: MeasureArguments, output: OutputArguments
) -> CheckReport:
    reading = dosimeter.take_reading()
    change = output.describe_change(reading)
    if output.save is not None:
        save_reading(reading, output.save)

    start, *_ = dosimeter.scope.roots
    counted = reading.count_kinds().most_common()
    shown = reading.keep_heaviest(output.top)
    firing = dict.fromkeys(map(KIND_KEY, shown.items))
    return CheckReport(
        reading=shown,
        counts=dict(counted),
        notes=dosimeter.checks.load_notes(firing),
        change=change,
        fallout=measure.weigh_fallout(dosimeter, output.top),
        history=measure.rank_history(start, output.top),
        noise=measure.judge_noise(reading),
    )


@dataclass(slots=True, kw_only=True, frozen=True)
class CheckCommand:
    name: str = 'check'
    summary: str = 'Find every smell in the paths, price it and grade the dose.'

    def run(
        self,
        *paths: PathArguments,
        measure: MeasureArguments | None = None,
        output: OutputArguments | None = None,
    ) -> int:
        measure = measure or MeasureArguments()
        output = output or OutputArguments()
        configuration = load_configuration(Path.cwd())
        scanner = RuleScanner(configuration=configuration)
        checks = open_checks(scanner).pick_checks(measure.only)
        if output.list_checks:
            print('\n'.join(checks.names))
            return ExitCode.PASSED

        if not paths:
            raise MissingPathError

        dosimeter = create_dosimeter(checks, build_reading_scope(paths, measure.files))
        report = build_report(dosimeter, measure, output)
        print(output.describe_report(report))
        return report.exit_code
