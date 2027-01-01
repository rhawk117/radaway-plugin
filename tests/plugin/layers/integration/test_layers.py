"""Each layer of the core imports only the layers under it, and nothing of the command line."""

import ast
import itertools
from typing import TYPE_CHECKING, TypeIs

import pytest
from radaway_core.source import load_corpus
from radaway_core.source.imports import read_import_targets
from radaway_core.util.grouping import group_by

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence
    from pathlib import Path

    from radaway_core.source import SourceFile

CORE = 'radaway_core'
COMMAND_LINE = frozenset(('cyclopts', 'radaway_cli'))
INSTRUCTIONS = 'instructions'
LAYERS = (
    'errors',
    'util',
    INSTRUCTIONS,
    'settings',
    'source',
    'checks',
    'measures',
    'report',
)
LAYER_PAIRS = tuple(itertools.combinations(LAYERS, 2))


def check_import(node: ast.AST) -> TypeIs[ast.Import | ast.ImportFrom]:
    return isinstance(node, ast.Import | ast.ImportFrom)


def list_targets(source: SourceFile) -> Iterator[str]:
    for statement in filter(check_import, ast.walk(source.tree)):
        yield from read_import_targets(source, statement)


def read_layer(module: str) -> str:
    package, _, inner = module.partition('.')
    layer, _, _ = inner.partition('.')
    return layer if package == CORE else package


def read_source_layer(source: SourceFile) -> str:
    return read_layer(source.module)


def read_imported_layers(sources: Sequence[SourceFile]) -> set[str]:
    targets = itertools.chain.from_iterable(map(list_targets, sources))
    return set(map(read_layer, targets))


@pytest.fixture(scope='module')
def layer_imports(repository_root: Path) -> dict[str, set[str]]:
    corpus = load_corpus((repository_root.joinpath('packages', 'core', 'src', CORE),))
    layers = group_by(corpus.files, read_source_layer)
    return {layer: read_imported_layers(sources) for layer, sources in layers.items() if layer}


class TestCoreLayers:
    def test_every_layer_has_its_place_in_the_order(
        self, layer_imports: dict[str, set[str]]
    ) -> None:
        assert layer_imports.keys() == set(LAYERS)

    def test_no_layer_imports_one_above_it(self, layer_imports: dict[str, set[str]]) -> None:
        upward = {
            f'{lower} imports {higher}'
            for lower, higher in LAYER_PAIRS
            if higher in layer_imports[lower]
        }
        assert not upward

    def test_reading_instructions_stands_apart(self, layer_imports: dict[str, set[str]]) -> None:
        users = {layer for layer, targets in layer_imports.items() if INSTRUCTIONS in targets}
        assert not users.difference((INSTRUCTIONS,))

    def test_the_core_imports_nothing_of_the_command_line(
        self, layer_imports: dict[str, set[str]]
    ) -> None:
        tied = {
            layer
            for layer, targets in layer_imports.items()
            if not targets.isdisjoint(COMMAND_LINE)
        }
        assert not tied
