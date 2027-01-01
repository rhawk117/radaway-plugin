"""Fallout: everything a production function drags down with it when it changes."""

import itertools
import operator
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import msgspec

from radaway_core.measures.fallout.graph import Graph, link_unit, list_injected
from radaway_core.measures.fallout.index import build_resolver, read_code_units
from radaway_core.measures.fallout.units import CONSTRUCTOR_NAMES, build_harness, group_by_owner
from radaway_core.util.grouping import group_by_identity
from radaway_core.util.ranking import ALL_RANKED, rank_top

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping

    from radaway_core.measures.fallout.graph import Links, Trace
    from radaway_core.measures.fallout.resolve import Resolver
    from radaway_core.measures.fallout.units import Harness, Unit
    from radaway_core.source.domain import Corpus, SourceFile


WEIGHT_ORDER = operator.attrgetter('weight', 'lines')
SIZE_ORDER = operator.attrgetter('lines')
LOAD_ORDER = operator.attrgetter('tests', 'lines')
UNIT_PART = operator.attrgetter('unit')
TRACE_PART = operator.attrgetter('trace')
TEST_PART = operator.attrgetter('test')
SUPPORT_PART = operator.attrgetter('support')
SURFACE_KEY = operator.attrgetter('is_surface')


@dataclass(slots=True, kw_only=True, frozen=True)
class Exposure:
    direct: frozenset[Unit] = frozenset()
    reachable: frozenset[Unit] = frozenset()
    support: frozenset[Unit] = frozenset()

    @property
    def reached_only(self) -> frozenset[Unit]:
        return self.reachable.difference(self.direct)


@dataclass(slots=True, kw_only=True, frozen=True)
class Contact:
    unit: Unit
    trace: Trace


def list_direct_contacts(trace: Trace) -> Iterator[Contact]:
    return (Contact(unit=unit, trace=trace) for unit in trace.direct)


def list_reached_contacts(trace: Trace) -> Iterator[Contact]:
    return (Contact(unit=unit, trace=trace) for unit in trace.reachable)


def expose_unit(direct: Sequence[Contact], reached: Sequence[Contact]) -> Exposure:
    traces = tuple(map(TRACE_PART, direct))
    tests = frozenset(map(TEST_PART, traces))
    support = frozenset().union(*map(SUPPORT_PART, traces))
    reachable = frozenset(contact.trace.test for contact in reached)
    return Exposure(direct=tests, support=support, reachable=reachable)


class Weight(msgspec.Struct, frozen=True, kw_only=True):
    function: str
    file: str
    line: int
    lines: int
    direct_tests: int
    test_lines: int
    support_units: int
    support_lines: int
    reachable_tests: int
    weight: int
    tests: Sequence[str] = ()

    @property
    def tested(self) -> bool:
        return bool(self.direct_tests or self.reachable_tests)

    def describe_line(self) -> str:
        place = f'{self.function} ({self.file}:{self.line})'
        return f'fallout {self.weight} {place}: {self.lines} lines, {self.direct_tests} tests'


class SupportLoad(msgspec.Struct, frozen=True, kw_only=True):
    name: str
    kind: str
    file: str
    line: int
    lines: int
    tests: int

    def describe_line(self) -> str:
        place = f'{self.name} ({self.file}:{self.line})'
        return f'support {place}: {self.lines} lines, used by {self.tests} tests'


def weigh_unit(unit: Unit, exposure: Exposure) -> Weight:
    test_lines = sum(test.lines for test in exposure.direct)
    support_lines = sum(support.lines for support in exposure.support)
    return Weight(
        function=unit.qualified_name,
        file=unit.site.file,
        line=unit.site.line,
        lines=unit.lines,
        direct_tests=len(exposure.direct),
        test_lines=test_lines,
        support_units=len(exposure.support),
        support_lines=support_lines,
        reachable_tests=len(exposure.reached_only),
        weight=unit.lines + test_lines + support_lines,
        tests=sorted(test.qualified_name for test in exposure.direct),
    )


def describe_load(unit: Unit, tests: int) -> SupportLoad:
    return SupportLoad(
        name=unit.qualified_name,
        kind=unit.kind,
        file=unit.site.file,
        line=unit.site.line,
        lines=unit.lines,
        tests=tests,
    )


def list_support_loads(traces: Sequence[Trace]) -> Iterator[SupportLoad]:
    supports = itertools.chain.from_iterable(map(SUPPORT_PART, traces))
    users = Counter(supports)
    return (describe_load(unit, tests) for unit, tests in users.items())


def keep_first[T](items: Sequence[T], top: int) -> Sequence[T]:
    return tuple(itertools.islice(items, top))


class FalloutReport(msgspec.Struct, frozen=True, kw_only=True):
    functions: int
    tests: int
    support_units: int
    ambiguous_references: int
    untested_functions: int
    weights: Sequence[Weight] = ()
    untested: Sequence[Weight] = ()
    load_bearing: Sequence[SupportLoad] = ()

    def describe_lines(self) -> Sequence[str]:
        every_row = itertools.chain(self.weights, self.load_bearing)
        return tuple(row.describe_line() for row in every_row)

    def keep_top(self, top: int) -> FalloutReport:
        if top == ALL_RANKED:
            return self
        return msgspec.structs.replace(
            self,
            weights=keep_first(self.weights, top),
            untested=keep_first(self.untested, top),
            load_bearing=keep_first(self.load_bearing, top),
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class Fallout:
    code: Sequence[Unit] = ()
    harness: Harness
    graph: Graph

    def count_ambiguous(self) -> int:
        return sum(links.ambiguous for links in self.graph.links.values())

    def expose_code(self, traces: Sequence[Trace]) -> Iterator[Exposure]:
        direct = itertools.chain.from_iterable(map(list_direct_contacts, traces))
        reached = itertools.chain.from_iterable(map(list_reached_contacts, traces))
        touching = group_by_identity(direct, UNIT_PART)
        reaching = group_by_identity(reached, UNIT_PART)
        for unit in self.code:
            yield expose_unit(touching.get(unit, ()), reaching.get(unit, ()))

    def weigh_code(self, traces: Sequence[Trace], files: frozenset[str]) -> Sequence[Weight]:
        weights = map(weigh_unit, self.code, self.expose_code(traces), strict=True)
        if not files:
            return tuple(weights)
        return tuple(weight for weight in weights if weight.file in files)

    def build_report(self, *, files: frozenset[str] = frozenset()) -> FalloutReport:
        traces = tuple(map(self.graph.trace_test, self.harness.tests))
        loads = list_support_loads(traces)
        weights = self.weigh_code(traces, files)
        untested = tuple(weight for weight in weights if not weight.tested)
        return FalloutReport(
            functions=len(weights),
            tests=len(traces),
            support_units=len(self.harness.units) - len(traces),
            ambiguous_references=self.count_ambiguous(),
            untested_functions=len(untested),
            weights=rank_top(weights, WEIGHT_ORDER),
            untested=rank_top(untested, SIZE_ORDER),
            load_bearing=rank_top(loads, LOAD_ORDER),
        )


def map_instance_surface(code: Sequence[Unit]) -> dict[Unit, Sequence[Unit]]:
    members = group_by_owner(code)
    return {
        unit: tuple(filter(SURFACE_KEY, members[unit.owner]))
        for unit in code
        if unit.owner and unit.name in CONSTRUCTOR_NAMES
    }


def read_code(files: Sequence[SourceFile]) -> Sequence[Unit]:
    found = map(read_code_units, files)
    return tuple(itertools.chain.from_iterable(found))


@dataclass(frozen=True, slots=True, kw_only=True)
class Linker:
    resolver: Resolver
    harness: Harness
    surfaces: Mapping[Unit, Sequence[Unit]] = field(default_factory=dict)

    def link_code(self, unit: Unit) -> Links:
        return link_unit(unit, self.resolver).add_code(self.surfaces.get(unit, ()))

    def link_test(self, unit: Unit) -> Links:
        return link_unit(unit, self.resolver).add_support(list_injected(unit, self.harness))

    def link_all(self, code: Sequence[Unit]) -> dict[Unit, Links]:
        linked = {unit: self.link_code(unit) for unit in code}
        linked.update((unit, self.link_test(unit)) for unit in self.harness.units)
        return linked


def build_fallout(corpus: Corpus) -> Fallout:
    code = read_code(corpus.code_files)
    harness = build_harness(corpus.test_files)
    resolver = build_resolver(corpus, code, harness.units)
    linker = Linker(resolver=resolver, harness=harness, surfaces=map_instance_surface(code))
    graph = Graph(links=linker.link_all(code))
    return Fallout(code=code, harness=harness, graph=graph)
