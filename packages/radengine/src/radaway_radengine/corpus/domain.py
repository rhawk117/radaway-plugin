"""Parsed source files of one package, and the functions, classes and calls found in them."""

import ast
import itertools
from dataclasses import dataclass, field
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import msgspec

from radaway_radengine.corpus.scope import (
    check_dunder,
    check_function_node,
    list_parameters,
    read_statements,
    read_tail_name,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_radengine.corpus.scope import FunctionNode

PROTOCOL_BASES = frozenset(('Protocol',))
PACKAGE_SEPARATOR = '.'
FIRST_LINE = 1


class Site(msgspec.Struct, frozen=True, kw_only=True):
    file: str
    line: int = FIRST_LINE


def read_top_package(module: str) -> str:
    package, _, _ = module.partition(PACKAGE_SEPARATOR)
    return package


def read_bound_name(alias: ast.alias) -> str:
    return alias.asname or read_top_package(alias.name)


def read_bound_module(alias: ast.alias) -> str:
    return alias.name if alias.asname is not None else read_top_package(alias.name)


@dataclass(slots=True, kw_only=True, frozen=True)
class SourceFile:
    path: str
    module: str
    tree: ast.Module
    text: str
    is_test: bool

    @property
    def depth(self) -> int:
        return len(PurePosixPath(self.path).parts)

    @property
    def package(self) -> str:
        return read_top_package(self.module)

    @property
    def imported_modules(self) -> dict[str, str]:
        imports = (node for node in ast.walk(self.tree) if isinstance(node, ast.Import))
        aliases = itertools.chain.from_iterable(node.names for node in imports)
        return {read_bound_name(alias): read_bound_module(alias) for alias in aliases}

    def locate_node(self, node: ast.AST) -> Site:
        return Site(file=self.path, line=getattr(node, 'lineno', FIRST_LINE))


@dataclass(slots=True, kw_only=True, frozen=True)
class FunctionInfo:
    source: SourceFile
    node: FunctionNode
    owner: ast.ClassDef | None

    @property
    def is_method(self) -> bool:
        return self.owner is not None

    @property
    def qualified_name(self) -> str:
        prefix = f'{self.owner.name}.' if self.owner else ''
        return f'{self.source.module}:{prefix}{self.node.name}'

    @property
    def site(self) -> Site:
        return self.source.locate_node(self.node)

    @property
    def parameters(self) -> list[str]:
        return list_parameters(self.node.args)

    @property
    def statements(self) -> list[ast.stmt]:
        return read_statements(self.node.body)

    @property
    def is_plain(self) -> bool:
        return not self.node.decorator_list and not check_dunder(self.node.name)


@dataclass(slots=True, kw_only=True, frozen=True)
class ClassInfo:
    source: SourceFile
    node: ast.ClassDef

    @property
    def name(self) -> str:
        return self.node.name

    @property
    def site(self) -> Site:
        return self.source.locate_node(self.node)

    @property
    def base_names(self) -> Sequence[str]:
        return tuple(map(read_tail_name, self.node.bases))

    @property
    def method_nodes(self) -> Sequence[FunctionNode]:
        return tuple(filter(check_function_node, self.node.body))

    @property
    def field_names(self) -> set[str]:
        annotated = (node for node in self.node.body if isinstance(node, ast.AnnAssign))
        return {node.target.id for node in annotated if isinstance(node.target, ast.Name)}

    @property
    def member_names(self) -> set[str]:
        methods = {node.name for node in self.method_nodes if not check_dunder(node.name)}
        return methods.union(self.field_names)

    @property
    def plain_methods(self) -> Sequence[FunctionNode]:
        return tuple(
            node
            for node in self.method_nodes
            if not node.decorator_list and not check_dunder(node.name)
        )

    @property
    def is_protocol(self) -> bool:
        return bool(PROTOCOL_BASES.intersection(self.base_names))


@dataclass(slots=True, kw_only=True, frozen=True)
class CallSite:
    source: SourceFile
    node: ast.Call
    in_condition: bool

    @property
    def callee(self) -> str:
        return read_tail_name(self.node.func)


@dataclass(slots=True, kw_only=True, frozen=True)
class Corpus:
    files: Sequence[SourceFile] = ()
    functions: Sequence[FunctionInfo] = ()
    classes: Sequence[ClassInfo] = ()
    calls: Mapping[str, Sequence[CallSite]] = field(default_factory=dict)
    skipped: Sequence[str] = ()

    @property
    def code_files(self) -> Sequence[SourceFile]:
        return tuple(source for source in self.files if not source.is_test)

    @property
    def test_files(self) -> Sequence[SourceFile]:
        return tuple(source for source in self.files if source.is_test)

    @property
    def module_paths(self) -> dict[str, str]:
        return {source.module: source.path for source in self.files}

    @property
    def code_functions(self) -> Sequence[FunctionInfo]:
        return tuple(function for function in self.functions if not function.source.is_test)

    @property
    def code_classes(self) -> Sequence[ClassInfo]:
        return tuple(info for info in self.classes if not info.source.is_test)
