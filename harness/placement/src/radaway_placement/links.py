"""The import links between the non-test modules of a package."""

import ast
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_radengine.corpus.imports import resolve_module
from radaway_radengine.detectors.imports import Placement, collect_edges

if TYPE_CHECKING:
    from collections.abc import Container, Iterator

    from radaway_radengine.corpus.domain import Corpus
    from radaway_radengine.detectors.imports import ImportEdge


@dataclass(frozen=True, slots=True, kw_only=True)
class Link:
    importer: str
    imported: str


def check_imports_only_modules(edge: ImportEdge, known: Container[str]) -> bool:
    node = edge.node
    if not isinstance(node, ast.ImportFrom):
        return False
    parent = resolve_module(edge.source, node)
    names_modules = all(f'{parent}.{alias.name}' in known for alias in node.names)
    return edge.target == parent and names_modules


def build_link(edge: ImportEdge) -> Link:
    return Link(importer=edge.source.module, imported=edge.target)


def select_edges(corpus: Corpus) -> Iterator[ImportEdge]:
    known = {source.module for source in corpus.files}
    tests = {source.module for source in corpus.test_files}
    edges = collect_edges(corpus)
    return (
        edge
        for edge in edges
        if edge.target not in tests and not check_imports_only_modules(edge, known)
    )


def read_links(corpus: Corpus) -> frozenset[Link]:
    edges = select_edges(corpus)
    return frozenset(map(build_link, edges))


def read_runtime_links(corpus: Corpus) -> frozenset[Link]:
    edges = select_edges(corpus)
    unguarded = (edge for edge in edges if edge.placement is not Placement.GUARDED)
    return frozenset(map(build_link, unguarded))
