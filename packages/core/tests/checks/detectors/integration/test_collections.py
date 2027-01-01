"""Collection operators, lists nothing changes, loose accumulators, cloned loops and dense lines."""

from typing import TYPE_CHECKING

from radaway_core.checks.detectors.clones import StructuralClones
from radaway_core.checks.detectors.collections_use import (
    AccumulatorLocals,
    CollectionOperators,
    UnmutatedLists,
)
from radaway_core.checks.detectors.density import DenseLines
from radaway_core.checks.detectors.domain import Limits

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.checks.detectors.domain import Detector
    from radaway_testkit.sources import SourceTree

OPERATORS = """
def link(units: set[str], known: set[str], extra: list[str]) -> set[str]:
    fresh = units - known
    names = [*extra] + ['tail']
    total = len(fresh) + len(names)
    return {str(total)}
"""
LISTS = """
def describe(rows: list[str]) -> list[str]:
    widths = [len(row) for row in rows]
    kept = [row for row in rows if row]
    kept.sort()
    print(max(widths), kept)
    returned = [row.upper() for row in rows]
    return returned


def collect(rows: list[str]) -> list[str]:
    found = []

    def keep(row: str) -> None:
        found.append(row)

    for row in rows:
        keep(row)
    return found
"""
ACCUMULATORS = """
from collections import Counter


def tally(rows: list[tuple[str, str]]) -> tuple[list[str], set[str], Counter[str]]:
    names = []
    kinds = set()
    counts = Counter()
    for name, kind in rows:
        names.append(name)
        kinds.add(kind)
        counts[kind] += 1
    return names, kinds, counts


def pair(rows: list[str]) -> dict[str, list[str]]:
    first = []
    second = {}
    for row in rows:
        first.append(row)
        second[row] = first
    return second
"""
LOOPS = """
class Graph:
    def __init__(self, links):
        self.links = links

    def close_support(self, test):
        reached = set()
        frontier = [test]
        while frontier:
            fresh = self.links[frontier.pop()].support.difference(reached)
            reached.update(fresh)
            frontier.extend(fresh)
        return reached

    def close_code(self, start):
        reached = set(start)
        frontier = list(start)
        while frontier:
            fresh = self.links[frontier.pop()].onward.difference(reached)
            reached.update(fresh)
            frontier.extend(fresh)
        return reached
"""
DENSE = """
import itertools
import operator


def mark_open(fences):
    opened = list(itertools.accumulate(fences, operator.xor, initial=False))[:-1]
    count = len(fences) + 1
    return opened, count
"""


class TestCollectionDetectors:
    collection_operators = CollectionOperators(limits=Limits())
    unmutated_lists = UnmutatedLists(limits=Limits())
    accumulator_locals = AccumulatorLocals(limits=Limits())
    structural_clones = StructuralClones(limits=Limits())
    dense_lines = DenseLines(limits=Limits())

    def find_summaries(
        self, source_tree: SourceTree, detector: Detector, text: str
    ) -> Sequence[str]:
        corpus = source_tree.load({'pkg/code.py': text})
        return tuple(finding.summary for finding in detector.find_problems(corpus))

    def test_operators_on_collections_are_named_by_line(self, source_tree: SourceTree) -> None:
        [summary] = self.find_summaries(source_tree, self.collection_operators, OPERATORS)
        assert 'lines 3, 4;' in summary

    def test_only_a_list_nothing_changes_or_returns_is_reported(
        self, source_tree: SourceTree
    ) -> None:
        [summary] = self.find_summaries(source_tree, self.unmutated_lists, LISTS)
        assert summary == 'pkg.code:describe builds widths as a list and never changes it'

    def test_three_filled_collections_are_one_value(self, source_tree: SourceTree) -> None:
        [summary] = self.find_summaries(source_tree, self.accumulator_locals, ACCUMULATORS)
        assert 'tally fills 3 empty collections (counts, kinds, names)' in summary

    def test_loops_that_differ_by_a_field_are_clones(self, source_tree: SourceTree) -> None:
        [summary] = self.find_summaries(source_tree, self.structural_clones, LOOPS)
        assert summary == (
            '2 loops share one shape modulo names and fields: '
            'pkg.code:Graph.close_support, pkg.code:Graph.close_code'
        )

    def test_a_line_over_the_expression_limit_is_dense(self, source_tree: SourceTree) -> None:
        [summary] = self.find_summaries(source_tree, self.dense_lines, DENSE)
        assert summary == 'pkg/code.py: 1 lines hold more than 4 expressions each'
