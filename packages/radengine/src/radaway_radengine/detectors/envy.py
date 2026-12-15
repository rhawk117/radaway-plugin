"""Detectors for code that reaches into other objects: envy, one-member parameters, constants."""

import ast
import itertools
import operator
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeIs

from radaway_core.grouping import group_by
from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.domain import Site
from radaway_radengine.corpus.imports import resolve_module
from radaway_radengine.corpus.scope import map_parents, walk_statements
from radaway_radengine.detectors.domain import Finding, keep_crowded

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_radengine.corpus.domain import Corpus, FunctionInfo, SourceFile
    from radaway_radengine.detectors.domain import Limits


SINGLE_CHARACTER = 1
SELF_NAME = 'self'
NO_USES = 0
COUNT_PART = operator.itemgetter(1)
NAME_PART = operator.attrgetter('name')
CONSTANT_KEY = operator.attrgetter('home', 'constant')


def read_receiver_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
        return node.value.id
    return None


def count_receivers(body: Sequence[ast.stmt], watched: set[str]) -> Counter[str]:
    nodes = walk_statements(body)
    names = filter(None, map(read_receiver_name, nodes))
    return Counter(name for name in names if name in watched)


@dataclass(frozen=True, slots=True, kw_only=True)
class FeatureEnvy:
    limits: Limits

    name: str = 'feature-envy'
    principle: Principle = Principle.TELL_DONT_ASK

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        methods = (function for function in corpus.code_functions if function.owner)
        return filter(None, map(self.inspect_method, methods))

    def inspect_method(self, method: FunctionInfo) -> Finding | None:
        usage = count_receivers(method.node.body, {SELF_NAME, *method.parameters})
        own = usage.pop(SELF_NAME, NO_USES)
        heaviest = max(usage.items(), key=COUNT_PART, default=None)
        if heaviest is None:
            return None
        other, count = heaviest
        if count < self.limits.envy_accesses or count <= own * self.limits.envy_ratio:
            return None
        summary = f'{method.qualified_name} reads {other}.* {count} times and self.* {own} times'
        return Finding(detector=self.name, summary=summary, measure=count, sites=(method.site,))


def describe_member_use(node: ast.Name, parents: dict[ast.AST, ast.AST]) -> str:
    parent = parents.get(node)
    holder = parents.get(parent) if parent else None
    called = isinstance(holder, ast.Call) and holder.func is parent
    attribute = parent.attr if isinstance(parent, ast.Attribute) and not called else ''
    constant = isinstance(parent, ast.Subscript) and isinstance(parent.slice, ast.Constant)
    index = f'[{ast.unparse(parent.slice)}]' if constant else ''
    return f'.{attribute}' if attribute else index


def read_member_uses(
    body: Sequence[ast.stmt], parameter: str, parents: dict[ast.AST, ast.AST]
) -> set[str]:
    return {
        describe_member_use(node, parents)
        for node in walk_statements(body)
        if isinstance(node, ast.Name) and node.id == parameter
    }


@dataclass(frozen=True, slots=True, kw_only=True)
class ParameterMemberOnly:
    limits: Limits

    name: str = 'parameter-member-only'
    principle: Principle = Principle.LAW_OF_DEMETER

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        functions = (function for function in corpus.code_functions if not function.owner)
        for function in functions:
            yield from self.inspect_function(function)

    def inspect_function(self, function: FunctionInfo) -> Iterator[Finding]:
        parents = map_parents(walk_statements(function.node.body))
        for parameter in function.parameters:
            used = read_member_uses(function.node.body, parameter, parents)
            yield from self.judge_parameter(function, parameter, used)

    def judge_parameter(
        self, function: FunctionInfo, parameter: str, used: set[str]
    ) -> Iterator[Finding]:
        if len(used) != 1 or '' in used:
            return
        summary = (
            f'{function.qualified_name} takes {parameter} but only reads {parameter}{used.pop()}'
        )
        yield Finding(detector=self.name, summary=summary, measure=1, sites=(function.site,))


def check_internal_import(node: ast.stmt, internal: str) -> TypeIs[ast.ImportFrom]:
    if not isinstance(node, ast.ImportFrom):
        return False

    module = node.module or ''
    return bool(node.level) or module.startswith(internal)


def check_constant_name(name: str) -> bool:
    return name.isupper() and len(name) > SINGLE_CHARACTER


@dataclass(frozen=True, slots=True, kw_only=True)
class ConstantImport:
    constant: str
    home: str
    source: SourceFile


type ReexportKey = tuple[str, str]


@dataclass(frozen=True, slots=True, kw_only=True)
class Origin:
    module: str
    constant: str


type Reexports = Mapping[ReexportKey, Origin]


@dataclass(frozen=True, slots=True, kw_only=True)
class Reexport:
    module: str
    bound: str
    origin: Origin

    @property
    def key(self) -> ReexportKey:
        return (self.module, self.bound)


def check_from_import(node: ast.stmt) -> TypeIs[ast.ImportFrom]:
    return isinstance(node, ast.ImportFrom)


def read_assigned_names(node: ast.stmt) -> Iterator[str]:
    if isinstance(node, ast.Assign):
        yield from (target.id for target in node.targets if isinstance(target, ast.Name))

    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        yield node.target.id


def list_reexports(source: SourceFile) -> Iterator[Reexport]:
    names = map(read_assigned_names, source.tree.body)
    assigned = set(itertools.chain.from_iterable(names))
    for node in filter(check_from_import, source.tree.body):
        module = resolve_module(source, node)
        yield from (
            Reexport(
                module=source.module,
                bound=alias.asname or alias.name,
                origin=Origin(module=module, constant=alias.name),
            )
            for alias in node.names
            if (alias.asname or alias.name) not in assigned
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class HomeIndex:
    reexports: Reexports

    def find_home(self, home: str, constant: str) -> Origin:
        seen: set[ReexportKey] = set()
        current: Origin = Origin(module=home, constant=constant)
        while (current.module, current.constant) not in seen:
            seen.add((current.module, current.constant))
            current = self.reexports.get((current.module, current.constant), current)
        return current

    def create_import(self, source: SourceFile, module: str, name: str) -> ConstantImport:
        home = self.find_home(module, name)
        return ConstantImport(constant=home.constant, home=home.module, source=source)


def list_constant_imports(source: SourceFile, index: HomeIndex) -> Iterator[ConstantImport]:
    imports = (node for node in source.tree.body if check_internal_import(node, source.package))
    for node in imports:
        module = resolve_module(source, node)
        names = filter(check_constant_name, map(NAME_PART, node.names))
        yield from (index.create_import(source, module, name) for name in names)


@dataclass(frozen=True, slots=True, kw_only=True)
class ConstantDependencies:
    limits: Limits

    name: str = 'constant-dependencies'
    principle: Principle = Principle.SINGLE_RESPONSIBILITY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        reexports = itertools.chain.from_iterable(map(list_reexports, corpus.files))
        index = HomeIndex(reexports={item.key: item.origin for item in reexports})
        listed = (list_constant_imports(source, index) for source in corpus.code_files)
        found = itertools.chain.from_iterable(listed)
        imports = tuple(found)
        yield from self.report_shared(imports)
        yield from self.report_hungry(imports)

    def report_shared(self, imports: Sequence[ConstantImport]) -> Iterator[Finding]:
        grouped = group_by(imports, CONSTANT_KEY)
        shared = keep_crowded(grouped, self.limits.constant_importers)
        return itertools.starmap(self.describe_shared, shared.items())

    def describe_shared(self, key: tuple[str, str], found: Sequence[ConstantImport]) -> Finding:
        _, constant = key
        sites = tuple(Site(file=item.source.path) for item in found)
        summary = f'{constant} is imported by {len(found)} modules'
        return Finding(detector=self.name, summary=summary, measure=len(found), sites=sites)

    def report_hungry(self, imports: Sequence[ConstantImport]) -> Iterator[Finding]:
        appetite = Counter(item.source.path for item in imports)
        least = self.limits.constant_imports
        hungry = {path: count for path, count in appetite.items() if count >= least}
        return itertools.starmap(self.describe_hungry, hungry.items())

    def describe_hungry(self, path: str, count: int) -> Finding:
        summary = f'{path} depends on {count} loose constants'
        return Finding(detector=self.name, summary=summary, measure=count, sites=(Site(file=path),))
