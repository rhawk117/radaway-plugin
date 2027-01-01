"""Detectors for knowledge spread across call sites instead of owned by a type."""

import ast
import itertools
import operator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.checks.detectors.domain import Finding, keep_crowded
from radaway_core.checks.taxonomy import Principle
from radaway_core.util.grouping import group_by

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_core.checks.detectors.domain import Limits
    from radaway_core.source.domain import (
        ClassInfo,
        Corpus,
        FunctionInfo,
        Site,
        SourceFile,
    )


TYPED_DICT_BASE = 'TypedDict'
GET_METHOD = 'get'
NAME_JOIN = ', '
MODULE_JOIN = ', '

CLUMP_KEY = operator.attrgetter('clump_key')
CARRIERS_KEY = operator.attrgetter('carriers_key')
NAMES_PART = operator.attrgetter('names')
FUNCTION_PART = operator.attrgetter('function')
KEY_PART = operator.attrgetter('key')
USERS_KEY = operator.attrgetter('users_key')
USES_PART = operator.attrgetter('uses')
SITE_PART = operator.attrgetter('site')
SITE_ORDER = operator.attrgetter('file', 'line')


@dataclass(frozen=True, slots=True, kw_only=True)
class Carrier:
    function: FunctionInfo
    names: frozenset[str] = frozenset()

    @property
    def clump_key(self) -> str:
        return NAME_JOIN.join(sorted(self.names))


@dataclass(frozen=True, slots=True, kw_only=True)
class Clump:
    names: frozenset[str] = frozenset()
    functions: Sequence[FunctionInfo] = ()

    @property
    def carriers_key(self) -> str:
        return NAME_JOIN.join(sorted(function.qualified_name for function in self.functions))


def build_clump(carriers: Sequence[Carrier]) -> Clump:
    names = frozenset().union(*map(NAMES_PART, carriers))
    functions = tuple(map(FUNCTION_PART, carriers))
    return Clump(names=names, functions=functions)


@dataclass(frozen=True, slots=True, kw_only=True)
class DataClumps:
    limits: Limits

    name: str = 'data-clumps'
    principle: Principle = Principle.DRY

    def list_carriers(self, function: FunctionInfo) -> Iterator[Carrier]:
        groups = itertools.combinations(sorted(function.parameters), self.limits.clump_size)
        return (Carrier(names=frozenset(group), function=function) for group in groups)

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        widest = self.limits.clump_max_params
        sized = (
            function for function in corpus.code_functions if len(function.parameters) <= widest
        )
        carriers = itertools.chain.from_iterable(map(self.list_carriers, sized))
        shared = keep_crowded(group_by(carriers, CLUMP_KEY), self.limits.clump_functions)
        clumps = map(build_clump, shared.values())
        return map(self.describe_clumps, group_by(clumps, CARRIERS_KEY).values())

    def describe_clumps(self, clumps: Sequence[Clump]) -> Finding:
        first, *_ = clumps
        merged = frozenset().union(*map(NAMES_PART, clumps))
        names = NAME_JOIN.join(sorted(merged))
        count = len(first.functions)
        summary = f'parameters {names} travel together through {count} functions'
        sites = sorted((function.site for function in first.functions), key=SITE_ORDER)
        return Finding(detector=self.name, summary=summary, measure=count, sites=sites)


@dataclass(frozen=True, slots=True, kw_only=True)
class KeyUse:
    key: str
    module: str
    site: Site


def read_literal_key(node: ast.AST) -> ast.expr | None:
    if isinstance(node, ast.Subscript):
        return node.slice
    fetched = isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    if fetched and node.func.attr == GET_METHOD:
        return next(iter(node.args), None)
    return None


def read_key_use(node: ast.AST, source: SourceFile) -> KeyUse | None:
    key = read_literal_key(node)
    if not isinstance(key, ast.Constant):
        return None

    if not isinstance(key.value, str):
        return None
    return KeyUse(key=key.value, module=source.module, site=source.locate_node(node))


def read_key_uses(source: SourceFile) -> Iterator[KeyUse]:
    uses = map(read_key_use, ast.walk(source.tree), itertools.repeat(source))
    return filter(None, uses)


def read_field_names(body: Sequence[ast.stmt]) -> Iterator[str]:
    annotated = (statement for statement in body if isinstance(statement, ast.AnnAssign))
    return (node.target.id for node in annotated if isinstance(node.target, ast.Name))


def list_declared_keys(classes: Sequence[ClassInfo]) -> set[str]:
    fields = (
        read_field_names(info.node.body) for info in classes if TYPED_DICT_BASE in info.base_names
    )
    return set(itertools.chain.from_iterable(fields))


@dataclass(frozen=True, slots=True, kw_only=True)
class KeySchema:
    key: str
    uses: Sequence[KeyUse] = ()

    @property
    def modules(self) -> frozenset[str]:
        return frozenset(use.module for use in self.uses)

    @property
    def users_key(self) -> str:
        return MODULE_JOIN.join(sorted(self.modules))


@dataclass(frozen=True, slots=True, kw_only=True)
class ImplicitSchema:
    limits: Limits

    name: str = 'implicit-schema'
    principle: Principle = Principle.FAIL_FAST

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        declared = list_declared_keys(corpus.classes)
        uses = itertools.chain.from_iterable(map(read_key_uses, corpus.code_files))
        undeclared = (use for use in uses if use.key not in declared)
        schemas = (
            KeySchema(key=key, uses=found) for key, found in group_by(undeclared, KEY_PART).items()
        )
        shared = group_by(schemas, USERS_KEY)
        inspected = map(self.inspect_schemas, shared.values())
        return filter(None, inspected)

    def inspect_schemas(self, schemas: Sequence[KeySchema]) -> Finding | None:
        first, *_ = schemas
        users = first.modules
        keys = tuple(map(KEY_PART, schemas))
        narrow = len(users) < self.limits.schema_modules
        if narrow or len(keys) < self.limits.schema_keys:
            return None
        uses = itertools.chain.from_iterable(map(USES_PART, schemas))
        sites = tuple(map(SITE_PART, uses))
        return self.describe_schema(users, keys, sites)

    def describe_schema(
        self, users: frozenset[str], keys: Sequence[str], found: Sequence[Site]
    ) -> Finding:
        summary = (
            f'keys {sorted(keys)} are indexed in {len(users)} '
            f'modules {sorted(users)} with no declared type'
        )
        return Finding(detector=self.name, summary=summary, measure=len(found), sites=found)
