"""Weighable units of code, and how the test side of a corpus holds together."""

import ast
import itertools
import operator
from dataclasses import dataclass, field
from enum import StrEnum, auto
from pathlib import PurePosixPath
from typing import TYPE_CHECKING, TypeGuard

from radaway_core.grouping import group_by, group_by_identity
from radaway_radengine.corpus.scope import (
    check_dunder,
    check_function_node,
    list_parameters,
    read_tail_name,
)

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from radaway_radengine.corpus.domain import Site, SourceFile


type UnitNode = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


SETUP_NAMES = frozenset((
    'setUp',
    'asyncSetUp',
    'setUpClass',
    'setup_method',
    'setup_class',
    'setup',
))


CONSTRUCTOR_NAMES = frozenset(('__init__', '__post_init__', '__new__'))


ACCESSOR_DECORATORS = ('property', 'cached_property', '.setter', '.getter')


DEPTH_ORDER = operator.attrgetter('source.depth')


class UnitKind(StrEnum):
    CODE = auto()
    TEST = auto()
    FIXTURE = auto()
    HELPER = auto()
    SETUP = auto()
    FAKE = auto()


FIXTURE_MARK = 'fixture'
AUTOUSE_MARK = 'autouse=True'
USEFIXTURES_MARK = 'usefixtures'
SUITE_PREFIX = 'Test'
TEST_PREFIX = 'test'
NAME_KEY = operator.attrgetter('name')
KIND_KEY = operator.attrgetter('kind')
OWNER_KEY = operator.attrgetter('owner')


def check_autouse_decorator(text: str) -> bool:
    return FIXTURE_MARK in text and AUTOUSE_MARK in text


def read_decorators(decorators: Sequence[ast.expr]) -> Sequence[str]:
    return tuple(map(ast.unparse, decorators))


def check_usefixtures_call(node: ast.expr) -> TypeGuard[ast.Call]:
    return isinstance(node, ast.Call) and read_tail_name(node.func) == USEFIXTURES_MARK


def check_text(value: object) -> TypeGuard[str]:
    return isinstance(value, str)


def read_fixture_names(arguments: Sequence[ast.expr]) -> Iterator[str]:
    values = (argument.value for argument in arguments if isinstance(argument, ast.Constant))
    return filter(check_text, values)


def read_used_fixtures(decorators: Sequence[ast.expr]) -> Iterator[str]:
    marked = filter(check_usefixtures_call, decorators)
    return itertools.chain.from_iterable(read_fixture_names(call.args) for call in marked)


@dataclass(frozen=True, slots=True, kw_only=True, eq=False)
class Unit:
    kind: UnitKind
    source: SourceFile
    node: UnitNode
    owner: ast.ClassDef | None

    @property
    def name(self) -> str:
        return self.node.name

    @property
    def is_code(self) -> bool:
        return self.kind is UnitKind.CODE

    @property
    def is_test(self) -> bool:
        return self.kind is UnitKind.TEST

    @property
    def qualified_name(self) -> str:
        prefix = f'{self.owner.name}.' if self.owner else ''
        return f'{self.source.module}:{prefix}{self.node.name}'

    @property
    def site(self) -> Site:
        return self.source.locate_node(self.node)

    @property
    def lines(self) -> int:
        return (self.node.end_lineno or self.node.lineno) - self.node.lineno + 1

    @property
    def is_accessor(self) -> bool:
        decorators = read_decorators(self.node.decorator_list)
        return any(text.endswith(ACCESSOR_DECORATORS) for text in decorators)

    @property
    def is_surface(self) -> bool:
        return self.is_accessor or check_dunder(self.node.name)

    @property
    def is_autouse(self) -> bool:
        decorators = read_decorators(self.node.decorator_list)
        return any(map(check_autouse_decorator, decorators))

    def list_requested_fixtures(self) -> Iterator[str]:
        if isinstance(self.node, ast.ClassDef):
            return
        yield from list_parameters(self.node.args)
        yield from read_used_fixtures(self.node.decorator_list)
        if self.owner:
            yield from read_used_fixtures(self.owner.decorator_list)


def classify_function(node: UnitNode, owner: ast.ClassDef | None) -> UnitKind:
    if node.name in SETUP_NAMES:
        return UnitKind.SETUP
    decorators = read_decorators(node.decorator_list)
    if any(FIXTURE_MARK in text for text in decorators):
        return UnitKind.FIXTURE
    suite = not owner or owner.name.startswith(SUITE_PREFIX)
    if suite and node.name.startswith(TEST_PREFIX):
        return UnitKind.TEST
    return UnitKind.HELPER


def read_member_unit(source: SourceFile, member: UnitNode, owner: ast.ClassDef) -> Unit:
    kind = classify_function(member, owner)
    return Unit(kind=kind, source=source, node=member, owner=owner)


def read_suite_units(source: SourceFile, suite: ast.ClassDef) -> Iterator[Unit]:
    for member in filter(check_function_node, suite.body):
        yield read_member_unit(source, member, suite)


def read_test_node(source: SourceFile, node: ast.stmt) -> Sequence[Unit]:
    if check_function_node(node):
        return (Unit(kind=classify_function(node, None), source=source, node=node, owner=None),)

    if not isinstance(node, ast.ClassDef):
        return ()

    if node.name.startswith(SUITE_PREFIX):
        return tuple(read_suite_units(source, node))

    return (Unit(kind=UnitKind.FAKE, source=source, node=node, owner=None),)


def check_in_scope(conftest: SourceFile, test: SourceFile) -> bool:
    if conftest is test:
        return True
    shared = conftest.path.endswith('conftest.py')
    folder = PurePosixPath(conftest.path).parent
    return shared and folder in PurePosixPath(test.path).parents


def index_by_kind(units: Iterable[Unit]) -> dict[UnitKind, Sequence[Unit]]:
    return group_by(units, KIND_KEY)


def index_by_name(units: Iterable[Unit]) -> dict[str, Sequence[Unit]]:
    return group_by(units, NAME_KEY)


@dataclass(frozen=True, slots=True, kw_only=True)
class Harness:
    units: Sequence[Unit] = ()
    fixtures: Mapping[str, Sequence[Unit]] = field(default_factory=dict)
    setups: Mapping[ast.ClassDef, Sequence[Unit]] = field(default_factory=dict)

    @property
    def tests(self) -> Sequence[Unit]:
        return tuple(unit for unit in self.units if unit.is_test)

    def find_fixture(self, name: str, user: Unit) -> Unit | None:
        named = self.fixtures.get(name, ())
        visible = (fixture for fixture in named if check_in_scope(fixture.source, user.source))
        return max(visible, key=DEPTH_ORDER, default=None)

    def list_autouse(self, test: Unit) -> Iterator[Unit]:
        fixtures = itertools.chain.from_iterable(self.fixtures.values())
        return (
            fixture
            for fixture in fixtures
            if fixture.is_autouse and check_in_scope(fixture.source, test.source)
        )

    def list_setups(self, test: Unit) -> Sequence[Unit]:
        return self.setups.get(test.owner, ()) if test.owner else ()


def group_by_owner(units: Iterable[Unit]) -> dict[ast.ClassDef, Sequence[Unit]]:
    owned = filter(OWNER_KEY, units)
    return group_by_identity(owned, OWNER_KEY)


def read_test_units(source: SourceFile) -> Iterator[Unit]:
    for node in source.tree.body:
        yield from read_test_node(source, node)


def build_harness(test_files: Sequence[SourceFile]) -> Harness:
    found = map(read_test_units, test_files)
    units = tuple(itertools.chain.from_iterable(found))
    kinds = index_by_kind(units)
    setups = group_by_owner(kinds.get(UnitKind.SETUP, ()))
    fixtures = index_by_name(kinds.get(UnitKind.FIXTURE, ()))
    return Harness(units=units, fixtures=fixtures, setups=setups)
