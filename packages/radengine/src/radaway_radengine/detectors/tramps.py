"""Tramp parameters: a parameter a function only forwards, to a callee that only forwards it too."""

import ast
import itertools
import operator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.grouping import group_by
from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.scope import (
    RECEIVER_NAMES,
    list_positional,
    map_parents,
    match_receiver,
    read_tail_name,
    walk_statements,
)
from radaway_radengine.detectors.domain import Finding

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_radengine.corpus.domain import ClassInfo, Corpus, FunctionInfo
    from radaway_radengine.detectors.domain import Limits

SUPER_RECEIVER = 'super'
UNANNOTATED = ''
NODE_NAME_KEY = operator.attrgetter('node.name')
PINNED_RECEIVERS: frozenset[str | None] = frozenset((None, SUPER_RECEIVER, *RECEIVER_NAMES))

type Definitions = Mapping[str, Sequence[FunctionInfo]]


def list_protocol_names(classes: Sequence[ClassInfo]) -> set[str]:
    return {info.name for info in classes if info.is_protocol}


def read_annotations(arguments: ast.arguments) -> dict[str, str]:
    named = itertools.chain(arguments.posonlyargs, arguments.args, arguments.kwonlyargs)
    return {arg.arg: read_tail_name(arg.annotation) for arg in named if arg.annotation}


def find_receiving_call(node: ast.Name, parents: dict[ast.AST, ast.AST]) -> ast.Call | None:
    parent = parents.get(node)
    keyword = isinstance(parent, ast.keyword)
    holder = parents.get(parent) if keyword and parent else parent
    receives = isinstance(holder, ast.Call) and (keyword or node in holder.args)
    return holder if receives else None


def check_base(owner: ast.ClassDef | None, candidate: ast.ClassDef | None) -> bool:
    if not owner or not candidate:
        return False

    return candidate.name in {read_tail_name(base) for base in owner.bases}


@dataclass(frozen=True, slots=True, kw_only=True)
class CallTarget:
    callee: str
    receiver: str | None

    @property
    def is_pinned(self) -> bool:
        return self.receiver in PINNED_RECEIVERS

    def check_candidate(self, candidate: FunctionInfo, owner: ast.ClassDef | None) -> bool:
        if self.receiver is None:
            return not candidate.is_method

        if not candidate.is_method:
            return False

        if self.receiver in RECEIVER_NAMES:
            return candidate.owner is owner

        if self.receiver == SUPER_RECEIVER:
            return check_base(owner, candidate.owner)

        return match_receiver(self.receiver, candidate.owner)


def read_call_target(func: ast.expr) -> CallTarget:
    receiver = read_tail_name(func.value) if isinstance(func, ast.Attribute) else None
    return CallTarget(callee=read_tail_name(func), receiver=receiver)


@dataclass(frozen=True, slots=True, kw_only=True)
class Binding:
    target: CallTarget
    argument: str
    keyword: str | None
    position: int
    owner: ast.ClassDef | None

    def check_target(self, candidate: FunctionInfo) -> bool:
        return self.target.check_candidate(candidate, self.owner)

    def name_parameter(self, function: FunctionInfo) -> str | None:
        if self.keyword is not None:
            return self.keyword

        positional = list_positional(function.node.args)
        return positional[self.position] if self.position < len(positional) else None

    def list_bound_names(self, candidates: Sequence[FunctionInfo]) -> Sequence[str]:
        targeted = tuple(filter(self.check_target, candidates))
        if targeted or self.target.is_pinned:
            names = map(self.name_parameter, targeted)
            return tuple(filter(None, names))

        methods = tuple(candidate for candidate in candidates if candidate.is_method)
        return (self.argument,) if methods else ()


@dataclass(frozen=True, slots=True, kw_only=True)
class FunctionBody:
    nodes: Sequence[ast.AST] = ()
    parents: dict[ast.AST, ast.AST] = field(default_factory=dict)
    bound: set[str] = field(default_factory=set)
    owner: ast.ClassDef | None

    def list_uses(self, parameter: str) -> Sequence[ast.Name]:
        return tuple(
            node for node in self.nodes if isinstance(node, ast.Name) and node.id == parameter
        )

    def list_receivers(self, uses: Sequence[ast.Name]) -> Sequence[ast.Call | None]:
        return tuple(find_receiving_call(node, self.parents) for node in uses)

    def bind_positional(self, node: ast.Name, call: ast.Call) -> Binding | None:
        arguments = call.args
        position = arguments.index(node)
        preceding = arguments[:position]
        if any(isinstance(argument, ast.Starred) for argument in preceding):
            return None

        return Binding(
            target=read_call_target(call.func),
            argument=node.id,
            keyword=None,
            position=position,
            owner=self.owner,
        )

    def bind_use(self, node: ast.Name) -> Binding | None:
        parent = self.parents.get(node)
        if isinstance(parent, ast.Call) and node in parent.args:
            return self.bind_positional(node, parent)

        if not isinstance(parent, ast.keyword):
            return None

        holder = self.parents.get(parent)
        if not isinstance(holder, ast.Call):
            return None

        return Binding(
            target=read_call_target(holder.func),
            argument=node.id,
            keyword=parent.arg,
            position=0,
            owner=self.owner,
        )

    def list_bindings(self, uses: Sequence[ast.Name]) -> Sequence[Binding]:
        bindings = map(self.bind_use, uses)
        return tuple(filter(None, bindings))


def read_function_body(function: FunctionInfo) -> FunctionBody:
    nodes = tuple(walk_statements(function.node.body))
    names = (node for node in nodes if isinstance(node, ast.Name))
    stored = {node.id for node in names if isinstance(node.ctx, ast.Store)}
    return FunctionBody(
        nodes=nodes,
        parents=map_parents(nodes),
        bound=stored.union(function.parameters),
        owner=function.owner,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class TrampSearch:
    defined: set[str] = field(default_factory=set)
    injected: set[str] = field(default_factory=set)

    def check_forwarded(self, body: FunctionBody, call: ast.Call | None) -> bool:
        if not call:
            return False

        shadowed = isinstance(call.func, ast.Name) and call.func.id in body.bound
        return not shadowed and read_tail_name(call.func) in self.defined

    def check_tramp(self, body: FunctionBody, parameter: str) -> bool:
        receivers = body.list_receivers(body.list_uses(parameter))
        forwarded = (self.check_forwarded(body, call) for call in receivers)
        return bool(receivers) and all(forwarded)

    def list_tramps(self, function: FunctionInfo) -> set[str]:
        body = read_function_body(function)
        typed = read_annotations(function.node.args)
        return {
            parameter
            for parameter in function.parameters
            if typed.get(parameter, UNANNOTATED) not in self.injected
            and self.check_tramp(body, parameter)
        }


@dataclass(frozen=True, slots=True, kw_only=True)
class Relay:
    function: str
    parameter: str


@dataclass(frozen=True, slots=True, kw_only=True)
class RelayIndex:
    relays: set[Relay] = field(default_factory=set)
    definitions: Definitions

    def check_binding(self, binding: Binding) -> bool:
        callee = binding.target.callee
        bound = binding.list_bound_names(self.definitions.get(callee, ()))
        return any(Relay(function=callee, parameter=name) in self.relays for name in bound)

    def check_relayed(self, body: FunctionBody, parameter: str) -> bool:
        bindings = body.list_bindings(body.list_uses(parameter))
        return any(map(self.check_binding, bindings))


def index_definitions(functions: Sequence[FunctionInfo]) -> dict[str, Sequence[FunctionInfo]]:
    return group_by(functions, NODE_NAME_KEY)


def list_relays(function: str, tramps: set[str]) -> Iterator[Relay]:
    return (Relay(function=function, parameter=parameter) for parameter in tramps)


@dataclass(frozen=True, slots=True, kw_only=True)
class TrampGraph:
    forwarded: dict[FunctionInfo, set[str]] = field(default_factory=dict)
    index: RelayIndex

    def list_chained(self, function: FunctionInfo) -> list[str]:
        body = read_function_body(function)
        tramps = self.forwarded[function]
        return sorted(
            parameter for parameter in tramps if self.index.check_relayed(body, parameter)
        )

    def map_chains(self) -> dict[FunctionInfo, list[str]]:
        chains = {function: self.list_chained(function) for function in self.forwarded}
        return {function: chained for function, chained in chains.items() if chained}


def build_tramp_graph(corpus: Corpus) -> TrampGraph:
    search = TrampSearch(
        defined={function.node.name for function in corpus.code_functions},
        injected=list_protocol_names(corpus.classes),
    )
    forwarded = {function: search.list_tramps(function) for function in corpus.code_functions}
    found = (list_relays(function.node.name, tramps) for function, tramps in forwarded.items())
    relays = set(itertools.chain.from_iterable(found))
    index = RelayIndex(relays=relays, definitions=index_definitions(corpus.code_functions))
    return TrampGraph(forwarded=forwarded, index=index)


@dataclass(frozen=True, slots=True, kw_only=True)
class TrampParameters:
    limits: Limits

    name: str = 'tramp-parameters'
    principle: Principle = Principle.LAW_OF_DEMETER

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        chains = build_tramp_graph(corpus).map_chains()
        return (self.describe_chain(function, chained) for function, chained in chains.items())

    def describe_chain(self, function: FunctionInfo, chained: Sequence[str]) -> Finding:
        summary = (
            f'{function.qualified_name} threads {", ".join(chained)} '
            f'to a callee that only forwards it too'
        )
        return Finding(
            detector=self.name,
            summary=summary,
            measure=len(chained),
            sites=(function.site,),
        )
