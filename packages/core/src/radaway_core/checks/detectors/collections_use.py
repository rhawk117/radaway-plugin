"""Detectors for how a function treats its collections: operators, mutation and accumulators."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.checks.detectors.bodies import read_function_body
from radaway_core.checks.detectors.domain import Finding
from radaway_core.checks.taxonomy import Principle
from radaway_core.source.domain import Site

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_core.checks.detectors.domain import Limits
    from radaway_core.source.domain import Corpus, FunctionInfo


def locate_lines(path: str, lines: Sequence[int]) -> Sequence[Site]:
    return tuple(Site(file=path, line=line) for line in lines)


@dataclass(frozen=True, slots=True, kw_only=True)
class CollectionOperators:
    limits: Limits

    name: str = 'collection-operator'
    principle: Principle = Principle.INTENTION_REVEALING_NAMES

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        bodies = map(read_function_body, corpus.code_functions)
        for body in bodies:
            lines = body.list_operator_lines()
            yield from self.describe_operators(body.function, lines)

    def describe_operators(self, function: FunctionInfo, lines: Sequence[int]) -> Iterator[Finding]:
        if not lines:
            return

        listed = ', '.join(map(str, lines))
        summary = (
            f'{function.qualified_name} applies -, +, |, & or ^ to collections on lines {listed}; '
            'name the operation with difference(), union(), intersection() or unpacking'
        )
        sites = locate_lines(function.source.path, lines)
        yield Finding(detector=self.name, summary=summary, measure=len(lines), sites=sites)


@dataclass(frozen=True, slots=True, kw_only=True)
class UnmutatedLists:
    limits: Limits

    name: str = 'unmutated-list'
    principle: Principle = Principle.KISS

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        bodies = map(read_function_body, corpus.code_functions)
        for body in bodies:
            names = body.list_unmutated_lists()
            yield from self.describe_lists(body.function, names)

    def describe_lists(self, function: FunctionInfo, names: Sequence[str]) -> Iterator[Finding]:
        if not names:
            return

        listed = ', '.join(names)
        summary = f'{function.qualified_name} builds {listed} as a list and never changes it'
        yield Finding(
            detector=self.name, summary=summary, measure=len(names), sites=(function.site,)
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class AccumulatorLocals:
    limits: Limits

    name: str = 'accumulator-locals'
    principle: Principle = Principle.SINGLE_RESPONSIBILITY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        bodies = map(read_function_body, corpus.code_functions)
        for body in bodies:
            names = body.list_accumulators()
            yield from self.describe_accumulators(body.function, names)

    def describe_accumulators(
        self, function: FunctionInfo, names: Sequence[str]
    ) -> Iterator[Finding]:
        if len(names) < self.limits.accumulator_locals:
            return

        listed = ', '.join(names)
        summary = (
            f'{function.qualified_name} fills {len(names)} empty collections ({listed}); '
            'they are one value: a dataclass with default_factory fields and an add method'
        )
        yield Finding(
            detector=self.name, summary=summary, measure=len(names), sites=(function.site,)
        )
