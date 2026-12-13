"""Reachability over an adjacency map: starts included, cycles closed, excluded nodes skipped."""

from radaway_core.graphs import AdjacencyEdges, walk_reachable

ADJACENCY = {'a': {'b'}, 'b': {'c', 'a'}, 'c': set(), 'd': {'a'}}


def test_everything_reachable_is_reached_once_despite_the_cycle() -> None:
    assert walk_reachable(['a'], AdjacencyEdges(adjacency=ADJACENCY)) == {'a', 'b', 'c'}


def test_an_excluded_node_is_never_entered() -> None:
    edges = AdjacencyEdges(adjacency=ADJACENCY, excluded=frozenset({'c'}))
    assert walk_reachable(['d'], edges) == {'d', 'a', 'b'}


def test_a_node_missing_from_the_map_has_no_edges() -> None:
    assert walk_reachable(['z'], AdjacencyEdges(adjacency=ADJACENCY)) == {'z'}
