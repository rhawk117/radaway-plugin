"""What each unit calls, and what each test reaches through its support and the code it calls."""

import dataclasses
import itertools
import operator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.measures.fallout.resolve import read_access_shapes, read_call_shapes
from radaway_core.util.graphs import walk_reachable

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping, Sequence

    from radaway_core.measures.fallout.resolve import CallShape, Resolution, Resolver
    from radaway_core.measures.fallout.units import Harness, Unit

NO_AMBIGUITY = 0
CODE_KEY = operator.attrgetter('is_code')
CODE_PART = operator.attrgetter('code')
POSSIBLE_PART = operator.attrgetter('possible')
UNITS_PART = operator.attrgetter('units')
CANDIDATES_PART = operator.attrgetter('candidates')


@dataclass(frozen=True, slots=True, kw_only=True)
class Links:
    code: set[Unit] = field(default_factory=set)
    possible: set[Unit] = field(default_factory=set)
    support: set[Unit] = field(default_factory=set)
    ambiguous: int = NO_AMBIGUITY

    @property
    def onward(self) -> set[Unit]:
        return self.code.union(self.possible)

    def add_code(self, extra: Iterable[Unit]) -> Links:
        return dataclasses.replace(self, code=self.code.union(extra))

    def add_support(self, extra: Iterable[Unit]) -> Links:
        return dataclasses.replace(self, support=self.support.union(extra))


def read_resolutions(
    unit: Unit, accesses: Sequence[CallShape], resolver: Resolver
) -> Sequence[Resolution]:
    calls = (resolver.resolve_call(shape, unit) for shape in read_call_shapes(unit.node))
    reads = (resolver.resolve_access(shape.name, shape.receiver, unit) for shape in accesses)
    return tuple(itertools.chain(calls, reads))


def build_links(
    unit: Unit, resolutions: Sequence[Resolution], references: Iterable[Sequence[Unit]]
) -> Links:
    targets = set().union(*map(UNITS_PART, resolutions)).difference((unit,))
    candidates = set().union(*map(CANDIDATES_PART, resolutions), *references)
    code = set(filter(CODE_KEY, targets))
    possible = set(filter(CODE_KEY, candidates)).difference((unit,))
    return Links(
        code=code,
        possible=possible,
        support=targets.difference(code),
        ambiguous=sum(found.ambiguous for found in resolutions),
    )


def link_unit(unit: Unit, resolver: Resolver) -> Links:
    accesses = read_access_shapes(unit.node)
    resolutions = read_resolutions(unit, accesses, resolver)
    references = (resolver.resolve_reference(shape, unit) for shape in accesses)
    return build_links(unit, resolutions, references)


def list_injected(unit: Unit, harness: Harness) -> Sequence[Unit]:
    requested = map(harness.find_fixture, unit.list_requested_fixtures(), itertools.repeat(unit))
    fixtures = (fixture for fixture in requested if fixture and fixture is not unit)
    if not unit.is_test:
        return tuple(fixtures)
    harnessed = itertools.chain(harness.list_autouse(unit), harness.list_setups(unit))
    return tuple(itertools.chain(fixtures, harnessed))


@dataclass(frozen=True, slots=True, kw_only=True)
class Trace:
    test: Unit
    support: set[Unit] = field(default_factory=set)
    direct: set[Unit] = field(default_factory=set)
    reachable: set[Unit] = field(default_factory=set)


@dataclass(frozen=True, slots=True, kw_only=True)
class SupportEdges:
    links: Mapping[Unit, Links] = field(default_factory=dict)

    def list_neighbours(self, node: Unit) -> set[Unit]:
        return self.links[node].support


@dataclass(frozen=True, slots=True, kw_only=True)
class OnwardEdges:
    links: Mapping[Unit, Links] = field(default_factory=dict)

    def list_neighbours(self, node: Unit) -> set[Unit]:
        return self.links[node].onward


@dataclass(frozen=True, slots=True, kw_only=True)
class Graph:
    links: Mapping[Unit, Links] = field(default_factory=dict)

    def close_support(self, test: Unit) -> set[Unit]:
        return walk_reachable(self.links[test].support, SupportEdges(links=self.links))

    def close_onward(self, starts: set[Unit]) -> set[Unit]:
        return walk_reachable(starts, OnwardEdges(links=self.links))

    def trace_test(self, test: Unit) -> Trace:
        support = self.close_support(test)
        linked = tuple(self.links[unit] for unit in itertools.chain((test,), support))
        direct = set().union(*map(CODE_PART, linked))
        possible = set().union(*map(POSSIBLE_PART, linked))
        reachable = self.close_onward(direct.union(possible)).difference(direct)
        return Trace(test=test, support=support, direct=direct, reachable=reachable)
