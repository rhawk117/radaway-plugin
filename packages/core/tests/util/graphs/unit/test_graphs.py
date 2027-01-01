"""Reachability over an adjacency map: starts included, cycles closed, excluded nodes skipped."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.util.graphs import AdjacencyEdges, walk_reachable

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

type Adjacency = Mapping[str, Collection[str]]


class TestWalkReachable:
    @pytest.fixture
    def adjacency(self) -> Adjacency:
        return {'a': {'b'}, 'b': {'c', 'a'}, 'c': set(), 'd': {'a'}}

    def test_everything_reachable_is_reached_once_despite_the_cycle(
        self, adjacency: Adjacency
    ) -> None:
        edges = AdjacencyEdges(adjacency=adjacency)
        assert walk_reachable(('a',), edges) == {'a', 'b', 'c'}

    def test_an_excluded_node_is_never_entered(self, adjacency: Adjacency) -> None:
        edges = AdjacencyEdges(adjacency=adjacency, excluded=frozenset({'c'}))
        assert walk_reachable(('d',), edges) == {'d', 'a', 'b'}

    def test_a_node_missing_from_the_map_has_no_edges(self, adjacency: Adjacency) -> None:
        edges = AdjacencyEdges(adjacency=adjacency)
        assert walk_reachable(('z',), edges) == {'z'}
