"""Resolves a call or attribute read to the units it can reach, by import, receiver and lineage."""

import ast
import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, TypeGuard

from radaway_radengine.corpus.domain import read_bound_module, read_bound_name
from radaway_radengine.corpus.imports import resolve_module
from radaway_radengine.corpus.scope import (
    RECEIVER_NAMES,
    check_dunder,
    match_receiver,
    read_tail_name,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_radengine.corpus.domain import SourceFile

    from radaway_fallout.units import Unit


UNKNOWN_RECEIVER = '?'
SINGLE = 1
SUPER_RECEIVER = 'super'
NO_RECEIVER = ''
WHOLE_MODULE = ''
BUILTIN_TYPES = (dict, list, set, frozenset, str, bytes, tuple, int, float, object)
BUILTIN_NAMES = map(dir, BUILTIN_TYPES)
BUILTIN_METHODS = frozenset(itertools.chain.from_iterable(BUILTIN_NAMES))


@dataclass(frozen=True, slots=True, kw_only=True)
class ImportedName:
    module: str
    name: str = WHOLE_MODULE

    @property
    def target(self) -> str:
        return f'{self.module}.{self.name}' if self.name else self.module


@dataclass(frozen=True, slots=True, kw_only=True)
class CallShape:
    name: str
    receiver: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Definition:
    module: str
    name: str
    units: Sequence[Unit] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class Resolution:
    units: Sequence[Unit] = ()
    candidates: Sequence[Unit] = ()

    @property
    def ambiguous(self) -> bool:
        return bool(self.candidates)


def read_receiver(value: ast.expr) -> str:
    if isinstance(value, ast.Name):
        return value.id
    if isinstance(value, ast.Call) and read_tail_name(value.func) == SUPER_RECEIVER:
        return SUPER_RECEIVER
    return UNKNOWN_RECEIVER


def read_call_shape(function: ast.expr) -> CallShape | None:
    if isinstance(function, ast.Name):
        return CallShape(name=function.id, receiver=NO_RECEIVER)
    if not isinstance(function, ast.Attribute):
        return None
    return CallShape(name=function.attr, receiver=read_receiver(function.value))


def list_calls(node: ast.AST) -> Iterator[ast.Call]:
    return (child for child in ast.walk(node) if isinstance(child, ast.Call))


def read_call_shapes(node: ast.AST) -> Sequence[CallShape]:
    shapes = (read_call_shape(call.func) for call in list_calls(node))
    return tuple(filter(None, shapes))


def check_loaded_reference(node: ast.AST) -> TypeGuard[ast.Name | ast.Attribute]:
    return isinstance(node, ast.Name | ast.Attribute) and isinstance(node.ctx, ast.Load)


def read_access_shapes(node: ast.AST) -> Sequence[CallShape]:
    called = {id(call.func) for call in list_calls(node)}
    loaded = filter(check_loaded_reference, ast.walk(node))
    shapes = (read_call_shape(reference) for reference in loaded if id(reference) not in called)
    return tuple(filter(None, shapes))


def read_plain_import(names: Sequence[ast.alias]) -> dict[str, ImportedName]:
    return {
        read_bound_name(alias): ImportedName(module=read_bound_module(alias)) for alias in names
    }


def read_from_import(module: str, names: Sequence[ast.alias]) -> dict[str, ImportedName]:
    return {
        alias.asname or alias.name: ImportedName(module=module, name=alias.name) for alias in names
    }


def read_import_node(source: SourceFile, node: ast.AST) -> dict[str, ImportedName]:
    if isinstance(node, ast.ImportFrom):
        return read_from_import(resolve_module(source, node), node.names)

    if isinstance(node, ast.Import):
        return read_plain_import(node.names)

    return {}


def read_import_table(source: SourceFile) -> dict[str, ImportedName]:
    table: dict[str, ImportedName] = {}
    for node in ast.walk(source.tree):
        table.update(read_import_node(source, node))
    return table


def choose_definition(found: Sequence[Definition], module: str) -> Resolution:
    exact = tuple(definition for definition in found if definition.module == module)
    match exact or found:
        case ():
            return Resolution()
        case (single,):
            return Resolution(units=single.units)
        case several:
            units = itertools.chain.from_iterable(definition.units for definition in several)
            return Resolution(candidates=tuple(units))


def pick_single(candidates: Sequence[Unit]) -> Resolution:
    if len(candidates) > SINGLE:
        return Resolution(candidates=candidates)
    return Resolution(units=candidates)


@dataclass(frozen=True, slots=True, kw_only=True)
class Lineage:
    ancestors: Mapping[ast.ClassDef, frozenset[str]] = field(default_factory=dict)

    def select_inherited(self, methods: Sequence[Unit], owner: ast.ClassDef) -> Sequence[Unit]:
        inherited = self.ancestors.get(owner, frozenset())
        return tuple(unit for unit in methods if unit.owner and unit.owner.name in inherited)

    def check_overrides(self, unit: Unit, owner: ast.ClassDef) -> bool:
        inherited = self.ancestors.get(unit.owner, frozenset()) if unit.owner else frozenset()
        return owner.name in inherited

    def select_overrides(self, methods: Sequence[Unit], owner: ast.ClassDef) -> Sequence[Unit]:
        return tuple(unit for unit in methods if self.check_overrides(unit, owner))


@dataclass(frozen=True, slots=True, kw_only=True)
class Resolver:
    lineage: Lineage
    definitions: Mapping[str, Sequence[Definition]] = field(default_factory=dict)
    methods: Mapping[str, Sequence[Unit]] = field(default_factory=dict)
    accessors: Mapping[str, Sequence[Unit]] = field(default_factory=dict)
    imports: Mapping[str, Mapping[str, ImportedName]] = field(default_factory=dict)

    def find_exported(self, module: str, name: str) -> Resolution:
        nested = f'{module}.'
        found = tuple(
            definition
            for definition in self.definitions.get(name, ())
            if definition.module == module or definition.module.startswith(nested)
        )
        return choose_definition(found, module)

    def resolve_own_method(self, name: str, caller: Unit) -> Resolution:
        owner = caller.owner
        if not owner:
            return Resolution()
        methods = self.methods.get(name, ())
        own = tuple(unit for unit in methods if unit.owner is owner)
        found = pick_single(own or self.lineage.select_inherited(methods, owner))
        overrides = self.lineage.select_overrides(methods, owner)
        candidates = tuple(itertools.chain(found.candidates, overrides))
        return Resolution(units=found.units, candidates=candidates)

    def resolve_member(self, imported: ImportedName, name: str) -> Resolution:
        exported = self.find_exported(imported.target, name)
        if exported.units or exported.ambiguous:
            return exported
        members = tuple(
            unit
            for unit in self.methods.get(name, ())
            if unit.owner and unit.owner.name == imported.name
        )
        return pick_single(members)

    def resolve_method(self, name: str, receiver: str) -> Resolution:
        candidates = self.methods.get(name, ())
        named = tuple(unit for unit in candidates if match_receiver(receiver, unit.owner))
        if named:
            return pick_single(named)
        if name in BUILTIN_METHODS or check_dunder(name):
            return Resolution()
        return pick_single(candidates)

    def resolve_super(self, name: str, caller: Unit) -> Resolution:
        if not caller.owner:
            return Resolution()
        methods = self.methods.get(name, ())
        return pick_single(self.lineage.select_inherited(methods, caller.owner))

    def resolve_access(self, name: str, receiver: str, caller: Unit) -> Resolution:
        if not receiver:
            return Resolution()
        candidates = self.accessors.get(name, ())
        if receiver in RECEIVER_NAMES:
            owned = tuple(
                unit for unit in candidates if caller.owner and unit.owner is caller.owner
            )
            return pick_single(owned)
        named = tuple(unit for unit in candidates if match_receiver(receiver, unit.owner))
        return pick_single(named or candidates)

    def resolve_reference(self, shape: CallShape, caller: Unit) -> Sequence[Unit]:
        if shape.receiver in RECEIVER_NAMES or shape.receiver == UNKNOWN_RECEIVER:
            return ()

        found = self.resolve_call(shape, caller)
        return tuple(itertools.chain(found.units, found.candidates))

    def resolve_call(self, shape: CallShape, caller: Unit) -> Resolution:
        table = self.imports.get(caller.source.module, {})
        imported = table.get(shape.receiver or shape.name)
        if not shape.receiver and imported:
            return self.find_exported(imported.module, imported.name)
        if not shape.receiver:
            return self.find_exported(caller.source.module, shape.name)
        if shape.receiver in RECEIVER_NAMES:
            return self.resolve_own_method(shape.name, caller)
        if shape.receiver == SUPER_RECEIVER:
            return self.resolve_super(shape.name, caller)
        if imported:
            return self.resolve_member(imported, shape.name)
        return self.resolve_method(shape.name, shape.receiver)
