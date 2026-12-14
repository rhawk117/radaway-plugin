"""Detector for import cycles, and the imports deferred into functions to dodge one."""

import ast
import itertools
import operator
from dataclasses import dataclass, field
from enum import StrEnum, auto
from typing import TYPE_CHECKING

from radaway_core.graphs import AdjacencyEdges, walk_reachable
from radaway_core.grouping import group_by, group_pairs
from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.domain import Site
from radaway_radengine.corpus.imports import read_import_targets
from radaway_radengine.corpus.scope import check_function_node
from radaway_radengine.detectors.domain import Finding

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_radengine.corpus.domain import Corpus, SourceFile
    from radaway_radengine.detectors.domain import Limits


class Placement(StrEnum):
    MODULE = auto()
    GUARDED = auto()
    FUNCTION = auto()


TYPE_CHECKING_GUARD = 'TYPE_CHECKING'
CYCLE_ARROW = ' -> '
DEFERRED_MEASURE = 1
PLACEMENT_KEY = operator.attrgetter('placement')
SITE_ORDER = operator.attrgetter('source.path', 'node.lineno')


@dataclass(frozen=True, slots=True, kw_only=True)
class ImportEdge:
    source: SourceFile
    target: str
    placement: Placement
    node: ast.AST

    @property
    def site(self) -> Site:
        return self.source.locate_node(self.node)

    @property
    def is_internal(self) -> bool:
        return self.target != self.source.module


def check_type_checking_name(test: ast.expr) -> bool:
    if isinstance(test, ast.Name):
        return test.id == TYPE_CHECKING_GUARD
    return isinstance(test, ast.Attribute) and test.attr == TYPE_CHECKING_GUARD


def check_type_checking_only(test: ast.expr) -> bool:
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And):
        return any(map(check_type_checking_only, test.values))
    return check_type_checking_name(test)


def check_type_checking_negated(test: ast.expr) -> bool:
    return (
        isinstance(test, ast.UnaryOp)
        and isinstance(test.op, ast.Not)
        and check_type_checking_name(test.operand)
    )


def list_guarded_branch(node: ast.AST) -> Sequence[ast.stmt]:
    if not isinstance(node, ast.If):
        return ()

    if check_type_checking_only(node.test):
        return node.body

    if check_type_checking_negated(node.test):
        return node.orelse

    return ()


def place_child(child: ast.AST, parent: PlacedNode) -> Placement:
    if check_function_node(child):
        return Placement.FUNCTION

    if any(child is statement for statement in list_guarded_branch(parent.node)):
        return Placement.GUARDED

    return parent.placement


@dataclass(frozen=True, slots=True, kw_only=True)
class PlacedNode:
    node: ast.AST
    placement: Placement

    def list_imports(self) -> Iterator[ast.Import | ast.ImportFrom]:
        children = ast.iter_child_nodes(self.node)
        return (child for child in children if isinstance(child, ast.Import | ast.ImportFrom))

    def build_edges(self, source: SourceFile) -> Iterator[ImportEdge]:
        for node in self.list_imports():
            placement = place_child(node, self)
            for target in read_import_targets(source, node):
                yield ImportEdge(source=source, target=target, placement=placement, node=node)


@dataclass(frozen=True, slots=True, kw_only=True)
class PlacementEdges:
    def list_neighbours(self, node: PlacedNode) -> Iterator[PlacedNode]:
        children = ast.iter_child_nodes(node.node)
        return (PlacedNode(node=child, placement=place_child(child, node)) for child in children)


def read_source_edges(source: SourceFile) -> Iterator[ImportEdge]:
    root = PlacedNode(node=source.tree, placement=Placement.MODULE)
    placed = walk_reachable((root,), PlacementEdges())
    return itertools.chain.from_iterable(node.build_edges(source) for node in placed)


def collect_edges(corpus: Corpus) -> Sequence[ImportEdge]:
    known = {source.module for source in corpus.files}
    edges = itertools.chain.from_iterable(map(read_source_edges, corpus.code_files))
    internal = (edge for edge in edges if edge.target in known and edge.is_internal)
    return sorted(internal, key=SITE_ORDER)


@dataclass(frozen=True, slots=True, kw_only=True)
class ImportGraph:
    forward: AdjacencyEdges[str] = field(default_factory=AdjacencyEdges)
    backward: AdjacencyEdges[str] = field(default_factory=AdjacencyEdges)

    def read_cycle(self, module: str) -> frozenset[str]:
        ahead = walk_reachable(self.forward.list_neighbours(module), self.forward)
        behind = walk_reachable(self.backward.list_neighbours(module), self.backward)
        return frozenset(ahead.intersection(behind))

    def find_cycles(self) -> set[frozenset[str]]:
        cycles = map(self.read_cycle, self.forward.adjacency)
        return set(filter(None, cycles))


def build_import_graph(edges: Sequence[ImportEdge]) -> ImportGraph:
    forward = group_pairs((edge.source.module, edge.target) for edge in edges)
    backward = group_pairs((edge.target, edge.source.module) for edge in edges)
    return ImportGraph(
        forward=AdjacencyEdges(adjacency=forward), backward=AdjacencyEdges(adjacency=backward)
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class ImportCycles:
    limits: Limits

    name: str = 'import-cycle'
    principle: Principle = Principle.SINGLE_RESPONSIBILITY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        placed = group_by(collect_edges(corpus), PLACEMENT_KEY)
        graph = build_import_graph(placed.get(Placement.MODULE, ()))
        found = graph.find_cycles()
        cycles = sorted(map(sorted, found))
        paths = corpus.module_paths
        yield from (self.describe_cycle(cycle, paths) for cycle in cycles)
        yield from map(self.describe_deferred, placed.get(Placement.FUNCTION, ()))

    def describe_cycle(self, cycle: Sequence[str], paths: Mapping[str, str]) -> Finding:
        sites = tuple(Site(file=paths[module]) for module in cycle)
        summary = f'runtime import cycle: {CYCLE_ARROW.join(cycle)}'
        return Finding(detector=self.name, summary=summary, measure=len(cycle), sites=sites)

    def describe_deferred(self, edge: ImportEdge) -> Finding:
        summary = (
            f'{edge.source.module} imports {edge.target} inside a function: a cycle being dodged?'
        )
        return Finding(
            detector=self.name, summary=summary, measure=DEFERRED_MEASURE, sites=(edge.site,)
        )
