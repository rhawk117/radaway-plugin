"""Detectors for classes that are not one thing: namespaces, split concerns, hidden states."""

import ast
import dataclasses
import itertools
import operator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, TypeGuard

from radaway_core.checks.detectors.abstraction import STATE_INITIALIZERS
from radaway_core.checks.detectors.domain import Finding
from radaway_core.checks.taxonomy import Principle
from radaway_core.source.scope import check_named, walk_statements
from radaway_core.util.graphs import AdjacencyEdges, walk_reachable
from radaway_core.util.grouping import group_by

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_core.checks.detectors.domain import Limits
    from radaway_core.source.domain import ClassInfo, Corpus
    from radaway_core.source.scope import FunctionNode

SOLITARY = 1
SELF_NAME = 'self'
GROUP_JOIN = ' / '
MEMBER_JOIN = ', '
HISTORY_JOIN = '; '
ATTRIBUTE_KEY = operator.attrgetter('attribute')
STATE_DESCRIPTION = operator.methodcaller('describe_history')


def check_self_attribute(node: ast.AST) -> TypeGuard[ast.Attribute]:
    return isinstance(node, ast.Attribute) and check_named(node.value, SELF_NAME)


def read_self_attributes(body: Sequence[ast.stmt]) -> set[str]:
    touched = filter(check_self_attribute, walk_statements(body))
    return {node.attr for node in touched}


def check_stateful(info: ClassInfo) -> bool:
    fields = any(isinstance(node, ast.AnnAssign | ast.Assign) for node in info.node.body)
    touched = any(read_self_attributes(method.body) for method in info.method_nodes)
    return fields or touched


def check_namespace(info: ClassInfo) -> bool:
    return not (info.base_names or info.node.decorator_list or check_stateful(info))


@dataclass(frozen=True, slots=True, kw_only=True)
class NamespaceClasses:
    limits: Limits

    name: str = 'namespace-class'
    principle: Principle = Principle.YAGNI

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        return map(self.describe_namespace, filter(check_namespace, corpus.code_classes))

    def describe_namespace(self, info: ClassInfo) -> Finding:
        count = len(info.method_nodes)
        summary = f'class {info.name} has {count} methods and no state: functions in a namespace'
        return Finding(detector=self.name, summary=summary, measure=count, sites=(info.site,))


def group_connected(adjacency: Mapping[str, set[str]]) -> set[frozenset[str]]:
    edges = AdjacencyEdges(adjacency=adjacency)
    return {frozenset(walk_reachable((method,), edges)) for method in adjacency}


@dataclass(frozen=True, slots=True, kw_only=True)
class Touch:
    method: str
    attribute: str


def list_touches(touches: Mapping[str, set[str]]) -> Iterator[Touch]:
    for method, attributes in touches.items():
        for attribute in attributes:
            yield Touch(method=method, attribute=attribute)


@dataclass(frozen=True, slots=True, kw_only=True)
class MethodLinks:
    touches: Mapping[str, set[str]] = field(default_factory=dict)
    holders: Mapping[str, Sequence[Touch]] = field(default_factory=dict)

    def list_sharers(self, method: str) -> set[str]:
        held = (self.holders.get(attribute, ()) for attribute in self.touches[method])
        return {touch.method for touch in itertools.chain.from_iterable(held)}

    def list_callers(self, method: str) -> set[str]:
        return {other for other, attributes in self.touches.items() if method in attributes}

    def link_method(self, method: str) -> set[str]:
        called = self.touches[method].intersection(self.touches)
        linked = self.list_sharers(method).union(called, self.list_callers(method))
        return linked.difference((method,))


def link_methods(touches: Mapping[str, set[str]]) -> dict[str, set[str]]:
    holders = group_by(list_touches(touches), ATTRIBUTE_KEY)
    links = MethodLinks(touches=touches, holders=holders)
    return {method: links.link_method(method) for method in touches}


def split_responsibilities(methods: Sequence[FunctionNode]) -> Sequence[Sequence[str]]:
    touches = {method.name: read_self_attributes(method.body) for method in methods}
    stateful = {method: attributes for method, attributes in touches.items() if attributes}
    connected = group_connected(link_methods(stateful))
    shared = (group for group in connected if len(group) > SOLITARY)
    return sorted(map(sorted, shared))


@dataclass(frozen=True, slots=True, kw_only=True)
class LowCohesion:
    limits: Limits

    name: str = 'low-cohesion'
    principle: Principle = Principle.SINGLE_RESPONSIBILITY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        yield from filter(None, map(self.inspect_class, corpus.code_classes))

    def inspect_class(self, info: ClassInfo) -> Finding | None:
        methods = info.plain_methods
        if len(methods) < self.limits.cohesion_methods:
            return None
        groups = split_responsibilities(methods)
        if len(groups) <= SOLITARY:
            return None
        listed = GROUP_JOIN.join(map(MEMBER_JOIN.join, groups))
        summary = f'class {info.name} is {len(groups)} unrelated classes sharing a name: {listed}'
        return Finding(detector=self.name, summary=summary, measure=len(groups), sites=(info.site,))


@dataclass(frozen=True, slots=True, kw_only=True)
class StateWrite:
    attribute: str
    value: str
    writer: str = ''


def read_state_write(node: ast.AST) -> StateWrite | None:
    if not isinstance(node, ast.Assign):
        return None
    target, *_ = node.targets
    value = node.value
    enumerated = isinstance(value, ast.Attribute) and value.attr.isupper()
    literal = isinstance(value, ast.Constant) or enumerated
    if not literal or not check_self_attribute(target):
        return None
    return StateWrite(attribute=target.attr, value=ast.unparse(value))


def list_method_writes(method: FunctionNode) -> Iterator[StateWrite]:
    nodes = walk_statements(method.body)
    writes = filter(None, map(read_state_write, nodes))
    return (dataclasses.replace(write, writer=method.name) for write in writes)


@dataclass(frozen=True, slots=True, kw_only=True)
class StateHistory:
    attribute: str
    values: frozenset[str] = frozenset()
    writers: frozenset[str] = frozenset()

    def check_machine(self) -> bool:
        several_writers = len(self.writers) > SOLITARY
        return several_writers and len(self.values) > SOLITARY

    def describe_history(self) -> str:
        return f'{self.attribute} in {sorted(self.values)} set by {sorted(self.writers)}'


def build_history(attribute: str, writes: Sequence[StateWrite]) -> StateHistory:
    values = frozenset(write.value for write in writes)
    writers = frozenset(write.writer for write in writes)
    return StateHistory(attribute=attribute, values=values, writers=writers)


def gather_histories(methods: Sequence[FunctionNode]) -> Sequence[StateHistory]:
    changing = (method for method in methods if method.name not in STATE_INITIALIZERS)
    writes = itertools.chain.from_iterable(map(list_method_writes, changing))
    grouped = group_by(writes, ATTRIBUTE_KEY)
    return tuple(build_history(attribute, found) for attribute, found in grouped.items())


@dataclass(frozen=True, slots=True, kw_only=True)
class ImplicitStateMachines:
    limits: Limits

    name: str = 'implicit-state-machine'
    principle: Principle = Principle.SINGLE_RESPONSIBILITY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        yield from filter(None, map(self.inspect_class, corpus.code_classes))

    def inspect_class(self, info: ClassInfo) -> Finding | None:
        histories = gather_histories(info.method_nodes)
        machines = tuple(history for history in histories if history.check_machine())
        if not machines:
            return None
        described = HISTORY_JOIN.join(map(STATE_DESCRIPTION, machines))
        summary = f'class {info.name} runs a state machine nobody declared: {described}'
        return Finding(
            detector=self.name, summary=summary, measure=len(machines), sites=(info.site,)
        )
