"""Reads what a function body does with its collections: what it binds, changes and returns."""

import ast
import itertools
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, TypeGuard

from radaway_radengine.corpus.scope import map_parents, read_tail_name, walk_statements

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_radengine.corpus.domain import FunctionInfo

SINGLE_ASSIGNMENT = 1
COLLECTION_DISPLAYS = (ast.List, ast.Set, ast.Dict, ast.ListComp, ast.SetComp, ast.DictComp)
LIST_DISPLAYS = (ast.List, ast.ListComp)
OPAQUE_OPERATORS = (ast.Sub, ast.Add, ast.BitOr, ast.BitAnd, ast.BitXor)
ESCAPING_PARENTS = (ast.Return, ast.Yield, ast.YieldFrom)
COLLECTION_BUILDERS = frozenset((
    'list',
    'set',
    'frozenset',
    'dict',
    'sorted',
    'Counter',
    'defaultdict',
    'deque',
))
COLLECTION_HINTS = COLLECTION_BUILDERS.union((
    'Sequence',
    'Mapping',
    'Set',
    'AbstractSet',
    'MutableSequence',
    'MutableMapping',
    'MutableSet',
))
EMPTY_BUILDERS = frozenset(('list', 'set', 'dict', 'Counter', 'defaultdict', 'deque'))
MUTATING_METHODS = frozenset((
    'append',
    'extend',
    'insert',
    'pop',
    'remove',
    'sort',
    'clear',
    'reverse',
    'update',
    'add',
    'discard',
    'setdefault',
    'popitem',
    'difference_update',
    'intersection_update',
))


@dataclass(frozen=True, slots=True, kw_only=True)
class Assignment:
    name: str
    value: ast.expr


def read_annotated_assignment(node: ast.AnnAssign) -> Assignment | None:
    if not isinstance(node.target, ast.Name):
        return None

    value = node.value
    return Assignment(name=node.target.id, value=value) if value else None


def read_assignment(node: ast.AST) -> Assignment | None:
    if isinstance(node, ast.AnnAssign):
        return read_annotated_assignment(node)

    if not isinstance(node, ast.Assign):
        return None

    targets = node.targets
    if len(targets) != SINGLE_ASSIGNMENT:
        return None

    target = targets[0]
    if not isinstance(target, ast.Name):
        return None

    return Assignment(name=target.id, value=node.value)


def check_collection_built(node: ast.expr) -> bool:
    if isinstance(node, COLLECTION_DISPLAYS):
        return True

    return isinstance(node, ast.Call) and read_tail_name(node.func) in COLLECTION_BUILDERS


def check_empty_collection(node: ast.expr) -> bool:
    if isinstance(node, ast.List | ast.Set):
        return not node.elts

    if isinstance(node, ast.Dict):
        return not node.keys

    if not isinstance(node, ast.Call):
        return False

    return not node.keywords and read_tail_name(node.func) in EMPTY_BUILDERS


def check_collection_hint(annotation: ast.expr | None) -> bool:
    if annotation is None:
        return False

    return read_tail_name(annotation) in COLLECTION_HINTS


def read_operands(node: ast.BinOp | ast.AugAssign) -> Sequence[ast.expr]:
    if isinstance(node, ast.AugAssign):
        return (node.target, node.value)

    return (node.left, node.right)


@dataclass(frozen=True, slots=True, kw_only=True)
class MutationIndex:
    nodes: Sequence[ast.AST] = ()
    parents: Mapping[ast.AST, ast.AST] = field(default_factory=dict)

    @property
    def loads(self) -> Sequence[ast.Name]:
        names = (node for node in self.nodes if isinstance(node, ast.Name))
        return tuple(name for name in names if isinstance(name.ctx, ast.Load))

    def check_mutating_use(self, use: ast.Name) -> bool:
        parent = self.parents.get(use)
        if isinstance(parent, ast.Attribute):
            return parent.attr in MUTATING_METHODS

        if isinstance(parent, ast.Subscript):
            return not isinstance(parent.ctx, ast.Load)

        return isinstance(parent, ESCAPING_PARENTS)

    @property
    def mutated_names(self) -> set[str]:
        return {use.id for use in self.loads if self.check_mutating_use(use)}

    @property
    def returned_names(self) -> set[str]:
        escapes = (node for node in self.nodes if isinstance(node, ESCAPING_PARENTS))
        values = tuple(escape.value for escape in escapes if escape.value)
        outer = itertools.chain.from_iterable(map(unwrap_escape, values))
        inner = itertools.chain.from_iterable(map(unwrap_escape, outer))
        return {item.id for item in inner if isinstance(item, ast.Name)}


def unwrap_escape(value: ast.expr) -> Sequence[ast.expr]:
    if isinstance(value, ast.IfExp):
        return (value.body, value.orelse)

    if isinstance(value, ast.Tuple | ast.List):
        return value.elts

    if isinstance(value, ast.Subscript | ast.Starred):
        return (value.value,)

    return (value,)


def read_mutation_index(function_node: ast.AST) -> MutationIndex:
    nodes = tuple(ast.walk(function_node))
    return MutationIndex(nodes=nodes, parents=map_parents(nodes))


@dataclass(frozen=True, slots=True, kw_only=True)
class FunctionBody:
    function: FunctionInfo
    nodes: Sequence[ast.AST] = ()
    mutations: MutationIndex

    @property
    def assignments(self) -> Sequence[Assignment]:
        found = map(read_assignment, self.nodes)
        return tuple(filter(None, found))

    @property
    def names(self) -> Sequence[ast.Name]:
        return tuple(node for node in self.nodes if isinstance(node, ast.Name))

    @property
    def stores(self) -> Counter[str]:
        stored = tuple(name.id for name in self.names if isinstance(name.ctx, ast.Store))
        return Counter(stored)

    @property
    def single_values(self) -> dict[str, ast.expr]:
        stores = self.stores
        bound = {assignment.name: assignment.value for assignment in self.assignments}
        return {name: value for name, value in bound.items() if stores[name] == SINGLE_ASSIGNMENT}

    @property
    def collection_names(self) -> set[str]:
        arguments = self.function.node.args.args
        hinted = {
            argument.arg for argument in arguments if check_collection_hint(argument.annotation)
        }
        bound = self.assignments
        built = {item.name for item in bound if check_collection_built(item.value)}
        return hinted.union(built)

    def check_opaque_operation(
        self, node: ast.AST, collections: set[str]
    ) -> TypeGuard[ast.BinOp | ast.AugAssign]:
        if not isinstance(node, ast.BinOp | ast.AugAssign):
            return False

        if not isinstance(node.op, OPAQUE_OPERATORS):
            return False

        operands = read_operands(node)
        named = tuple(operand for operand in operands if isinstance(operand, ast.Name))
        built = any(map(check_collection_built, operands))
        return built or any(operand.id in collections for operand in named)

    def list_operator_lines(self) -> list[int]:
        collections = self.collection_names
        operations = tuple(
            node for node in self.nodes if self.check_opaque_operation(node, collections)
        )
        lines = {operation.lineno for operation in operations}
        return sorted(lines)

    def list_unmutated_lists(self) -> list[str]:
        values = self.single_values
        lists = {name for name, value in values.items() if isinstance(value, LIST_DISPLAYS)}
        touched = self.mutations.mutated_names.union(self.mutations.returned_names)
        unmutated = lists.difference(touched)
        return sorted(unmutated)

    def list_accumulators(self) -> list[str]:
        values = self.single_values
        empty = {name for name, value in values.items() if check_empty_collection(value)}
        filled = empty.intersection(self.mutations.mutated_names)
        return sorted(filled)


def read_function_body(function: FunctionInfo) -> FunctionBody:
    nodes = tuple(walk_statements(function.statements))
    mutations = read_mutation_index(function.node)
    return FunctionBody(function=function, nodes=nodes, mutations=mutations)
