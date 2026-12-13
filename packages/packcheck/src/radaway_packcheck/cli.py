"""The packcheck command line: how noisy each rule is on real code."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

from cyclopts import Parameter
from radaway_astgrep import RuleScanner
from radaway_core.cli import EXIT_FAILED, EXIT_OK, Program, create_app, run_app
from radaway_core.settings import load_configuration

from radaway_packcheck.fixtures import FixtureSet
from radaway_packcheck.services import NoiseMeter

if TYPE_CHECKING:
    from collections.abc import Sequence

    from cyclopts import App

PROGRAM = Program(
    name='radaway-packcheck',
    help='Measure how often the rule pack fires on real code, and render its expected outputs.',
)

type CorpusArguments = Annotated[Path, Parameter(help='real code to measure')]
type RuleOption = Annotated[str, Parameter(help='measure only this rule id')]
type LimitOption = Annotated[float, Parameter(help='hits per thousand code lines allowed')]
type FixturesArgument = Annotated[Path, Parameter(help='the pack fixtures directory')]


@Parameter(name='*')
@dataclass(slots=True, kw_only=True, frozen=True)
class NoiseArguments:
    rule: RuleOption = ''
    limit: LimitOption = 5.0


@dataclass(slots=True, kw_only=True, frozen=True)
class NoiseCommand:
    name: str = 'noise'
    summary: str = (
        'hits per thousand code lines for each rule, including your configured rules, '
        'against a limit'
    )

    def run(self, *corpora: CorpusArguments, arguments: NoiseArguments | None = None) -> int:
        options = arguments or NoiseArguments()
        configuration = load_configuration(Path.cwd())
        meter = NoiseMeter(scanner=RuleScanner(configuration=configuration), limit=options.limit)
        verdicts = meter.measure_noise(corpora, options.rule)
        lines = tuple(verdict.describe_line() for verdict in verdicts)
        print('\n'.join(lines))
        return EXIT_OK if all(verdict.passed for verdict in verdicts) else EXIT_FAILED


@dataclass(slots=True, kw_only=True, frozen=True)
class ExpectCommand:
    name: str = 'expect'
    summary: str = 'rewrite the expected rule hits, detector counts and fallout of the fixtures'

    def run(self, fixtures: FixturesArgument, /) -> int:
        fixture_set = FixtureSet(root=fixtures.resolve(), scanner=RuleScanner())
        written = fixture_set.write_expected()
        lines = tuple(str(path) for path in written)
        print('\n'.join(lines))
        return EXIT_OK


def create_packcheck_app() -> App:
    return create_app(PROGRAM, (NoiseCommand(), ExpectCommand()))


def main(argv: Sequence[str] | None = None) -> int:
    return run_app(PROGRAM.name, create_packcheck_app(), argv)
