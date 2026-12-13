"""Resolves pytest arguments for the pytest action, then summarizes its run."""

import argparse
import os
import secrets
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from ci_results import read_coverage_summary, read_junit_report
from ci_summary import SummaryContext, render_step_summary

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

SEED_BITS = 32


@dataclass(slots=True, kw_only=True, frozen=True)
class PytestRun:
    results_dir: Path
    workers: str
    random_seed: int
    markers: str
    extra_arguments: Sequence[str] = ()

    @property
    def junit_report(self) -> Path:
        return self.results_dir.joinpath('junit.xml')

    @property
    def coverage_html(self) -> Path:
        return self.results_dir.joinpath('htmlcov')

    @property
    def marker_arguments(self) -> Sequence[str]:
        if not self.markers:
            return ()
        return ('-m', self.markers)

    @property
    def arguments(self) -> Sequence[str]:
        return (
            '--numprocesses',
            self.workers,
            '--dist',
            'worksteal',
            '--randomly-seed',
            str(self.random_seed),
            '--junitxml',
            str(self.junit_report),
            '--cov-report',
            f'html:{self.coverage_html}',
            *self.marker_arguments,
            *self.extra_arguments,
        )


def parse_random_seed(value: str) -> int | None:
    if not value:
        return None
    return int(value)


def split_pytest_arguments(value: str) -> Sequence[str]:
    lines = map(str.strip, value.splitlines())
    return tuple(filter(None, lines))


def choose_random_seed(requested: int | None) -> int:
    if requested is None:
        return secrets.randbits(SEED_BITS)
    return requested


def write_step_outputs(outputs: Mapping[str, str]) -> None:
    output_file = os.getenv('GITHUB_OUTPUT', '')
    if not output_file:
        return
    with Path(output_file).open('a', encoding='utf-8') as step_outputs:
        step_outputs.writelines(f'{name}={value}\n' for name, value in outputs.items())


def resolve_pytest_run(arguments: argparse.Namespace) -> int:
    run = PytestRun(
        results_dir=arguments.results_dir,
        workers=arguments.workers,
        random_seed=choose_random_seed(arguments.random_seed),
        markers=arguments.markers,
        extra_arguments=arguments.pytest_args,
    )
    write_step_outputs({
        'random-seed': str(run.random_seed),
        'junit-report': str(run.junit_report),
        'coverage-html': str(run.coverage_html),
    })
    sys.stdout.write(''.join(f'{argument}\0' for argument in run.arguments))
    return 0


def summarize_pytest_run(arguments: argparse.Namespace) -> int:
    try:
        report = read_junit_report(arguments.junit_report)
    except FileNotFoundError:
        sys.stdout.write('## :x: pytest wrote no JUnit report, see the job log\n')
        return 1

    context = SummaryContext(
        random_seed=arguments.random_seed,
        workers=arguments.workers,
    )
    coverage = read_coverage_summary()
    sys.stdout.write(render_step_summary(report, coverage, context))
    return 0


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='pytest_ci',
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    verbs = parser.add_subparsers(dest='verb', required=True)

    resolve_parser = verbs.add_parser('resolve', help='print pytest arguments, NUL ended')
    resolve_parser.add_argument('--results-dir', type=Path, required=True)
    resolve_parser.add_argument('--workers', required=True)
    resolve_parser.add_argument('--markers', default='')
    resolve_parser.add_argument('--random-seed', type=parse_random_seed, default=None)
    resolve_parser.add_argument('--pytest-args', type=split_pytest_arguments, default='')

    summarize_parser = verbs.add_parser('summarize', help='print step summary Markdown')
    summarize_parser.add_argument('--junit-report', type=Path, required=True)
    summarize_parser.add_argument('--random-seed', type=int, required=True)
    summarize_parser.add_argument('--workers', required=True)

    return parser


def main() -> int:
    arguments = create_parser().parse_args()
    if arguments.verb == 'resolve':
        return resolve_pytest_run(arguments)

    return summarize_pytest_run(arguments)


if __name__ == '__main__':
    raise SystemExit(main())
