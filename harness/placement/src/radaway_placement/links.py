"""The import links between the non-test modules of a package."""

import ast
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_radengine.corpus.imports import resolve_module
from radaway_radengine.detectors.imports import Placement, collect_edges

if TYPE_CHECKING:
    from collections.abc import Container

    from radaway_radengine.corpus.domain import Corpus
    from radaway_radengine.detectors.imports import ImportEdge


@dataclass(frozen=True, slots=True, kw_only=True)
class Link:
    importer: str
    imported: str


def check_imports_only_modules(edge: ImportEdge, known: Container[str]) -> bool:
    """Tell whether the edge is the one to a package whose every imported name is a module."""
    node = edge.node
    if not isinstance(node, ast.ImportFrom):
        return False
    parent = resolve_module(edge.source, node)
    names_modules = all(f'{parent}.{alias.name}' in known for alias in node.names)
    return edge.target == parent and names_modules


def build_link(edge: ImportEdge) -> Link:
    return Link(importer=edge.source.module, imported=edge.target)


def read_links(corpus: Corpus, *, keep_guarded: bool = True) -> frozenset[Link]:
    """Return the distinct links; a link seen both guarded and unguarded counts as unguarded.

    With keep_guarded false, links that exist only under a TYPE_CHECKING guard are left out.
    """
    known = {source.module for source in corpus.files}
    tests = {source.module for source in corpus.test_files}
    edges = tuple(
        edge
        for edge in collect_edges(corpus)
        if edge.target not in tests and not check_imports_only_modules(edge, known)
    )
    if keep_guarded:
        return frozenset(map(build_link, edges))
    unguarded = (edge for edge in edges if edge.placement is not Placement.GUARDED)
    return frozenset(map(build_link, unguarded))
