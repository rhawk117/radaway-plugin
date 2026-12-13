"""Everything reachable from a set of starting nodes, for any graph that can list a node's edges."""

from collections.abc import Hashable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Collection, Iterable, Mapping


@runtime_checkable
class Neighbourhood[T: Hashable](Protocol):
    def list_neighbours(self, node: T) -> Iterable[T]: ...


@dataclass(frozen=True, slots=True, kw_only=True)
class AdjacencyEdges[T: Hashable]:
    adjacency: Mapping[T, Collection[T]] = field(default_factory=dict)
    excluded: Collection[T] = field(default_factory=frozenset)

    def list_neighbours(self, node: T) -> Iterable[T]:
        linked = self.adjacency.get(node, ())
        return (neighbour for neighbour in linked if neighbour not in self.excluded)


def walk_reachable[T: Hashable](starts: Iterable[T], neighbourhood: Neighbourhood[T]) -> set[T]:
    reached = set(starts)
    frontier = list(reached)
    while frontier:
        node = frontier.pop()
        fresh = set(neighbourhood.list_neighbours(node)).difference(reached)
        reached.update(fresh)
        frontier.extend(fresh)
    return reached
