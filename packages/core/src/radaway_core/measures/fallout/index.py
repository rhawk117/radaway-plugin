"""Builds the resolver for a corpus: its code units, definitions, methods, accessors and lineage."""

import ast
import itertools
import operator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.measures.fallout.resolve import Definition, Lineage, Resolver, read_import_table
from radaway_core.measures.fallout.units import CONSTRUCTOR_NAMES, Unit, UnitKind, index_by_name
from radaway_core.source.scope import check_function_node, read_tail_name
from radaway_core.util.graphs import walk_reachable
from radaway_core.util.grouping import group_by, group_pairs

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from radaway_core.source.domain import ClassInfo, Corpus, SourceFile

NAME_KEY = operator.attrgetter('name')
ACCESSOR_KEY = operator.attrgetter('is_accessor')
PATH_KEY = operator.attrgetter('source.path')


def read_code_node(source: SourceFile, node: ast.stmt) -> Sequence[Unit]:
    if check_function_node(node):
        return (Unit(kind=UnitKind.CODE, source=source, node=node, owner=None),)

    if not isinstance(node, ast.ClassDef):
        return ()

    members = filter(check_function_node, node.body)
    return tuple(
        Unit(kind=UnitKind.CODE, source=source, node=member, owner=node) for member in members
    )


def read_code_units(source: SourceFile) -> Iterator[Unit]:
    found = (read_code_node(source, node) for node in source.tree.body)
    return itertools.chain.from_iterable(found)


@dataclass(frozen=True, slots=True, kw_only=True)
class ClassDefinitions:
    source: SourceFile
    constructors: Sequence[Unit] = ()

    def define_class(self, node: ast.ClassDef) -> Definition:
        units = tuple(unit for unit in self.constructors if unit.owner is node)
        return Definition(module=self.source.module, name=node.name, units=units)


def collect_class_definitions(source: SourceFile, units: Sequence[Unit]) -> Iterator[Definition]:
    classes = (node for node in source.tree.body if isinstance(node, ast.ClassDef))
    constructors = tuple(unit for unit in units if unit.name in CONSTRUCTOR_NAMES)
    definitions = ClassDefinitions(source=source, constructors=constructors)
    return map(definitions.define_class, classes)


def check_module_function(unit: Unit) -> bool:
    return unit.owner is None and not unit.is_test


def define_function(unit: Unit) -> Definition:
    return Definition(module=unit.source.module, name=unit.name, units=(unit,))


def collect_function_definitions(units: Iterable[Unit]) -> Iterator[Definition]:
    return map(define_function, filter(check_module_function, units))


def check_owned_code(unit: Unit) -> bool:
    return not unit.is_test and unit.owner is not None


@dataclass(frozen=True, slots=True, kw_only=True)
class BaseEdges:
    classes: Mapping[str, Sequence[ast.ClassDef]] = field(default_factory=dict)

    def list_neighbours(self, node: ast.ClassDef) -> Iterator[ast.ClassDef]:
        found = (self.classes.get(name, ()) for name in map(read_tail_name, node.bases))
        return itertools.chain.from_iterable(found)


def trace_ancestors(
    start: ast.ClassDef, classes: Mapping[str, Sequence[ast.ClassDef]]
) -> frozenset[str]:
    lineage = walk_reachable((start,), BaseEdges(classes=classes))
    bases = itertools.chain.from_iterable(node.bases for node in lineage)
    return frozenset(map(read_tail_name, bases))


def map_lineage(infos: Sequence[ClassInfo]) -> Lineage:
    classes = group_pairs((info.name, info.node) for info in infos)
    ancestors = {info.node: trace_ancestors(info.node, classes) for info in infos}
    return Lineage(ancestors=ancestors)


def index_definitions(
    files: Sequence[SourceFile], code: Sequence[Unit], units: Sequence[Unit]
) -> dict[str, Sequence[Definition]]:
    owned = group_by(code, PATH_KEY)
    classes = (collect_class_definitions(source, owned.get(source.path, ())) for source in files)
    definitions = itertools.chain(
        collect_function_definitions(units), itertools.chain.from_iterable(classes)
    )
    return group_by(definitions, NAME_KEY)


def index_methods(units: Sequence[Unit]) -> dict[str, Sequence[Unit]]:
    return index_by_name(filter(check_owned_code, units))


def index_accessors(code: Sequence[Unit]) -> dict[str, Sequence[Unit]]:
    return index_by_name(filter(ACCESSOR_KEY, code))


def build_resolver(corpus: Corpus, code: Sequence[Unit], tests: Sequence[Unit]) -> Resolver:
    units = tuple(itertools.chain(code, tests))
    return Resolver(
        definitions=index_definitions(corpus.code_files, code, units),
        methods=index_methods(units),
        accessors=index_accessors(code),
        imports={source.module: read_import_table(source) for source in corpus.files},
        lineage=map_lineage(corpus.classes),
    )
