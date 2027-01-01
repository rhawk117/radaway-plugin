"""Counters over the nodes one function owns: decision points and reads off the receiver."""

import ast
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

type FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef

DEFINITIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
BRANCHES = (
    ast.If,
    ast.IfExp,
    ast.For,
    ast.AsyncFor,
    ast.While,
    ast.ExceptHandler,
    ast.match_case,
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Ownership:
    owned: Sequence[ast.AST] = ()
    nested: Sequence[FunctionNode] = ()


def split_children(node: ast.AST) -> Ownership:
    children = tuple(ast.iter_child_nodes(node))
    nested = tuple(child for child in children if isinstance(child, DEFINITIONS))
    owned = tuple(child for child in children if not isinstance(child, DEFINITIONS))
    return Ownership(owned=owned, nested=nested)


def split_function(function: FunctionNode) -> Ownership:
    owned: list[ast.AST] = []
    nested: list[FunctionNode] = []
    pending: list[ast.AST] = [function]
    while pending:
        children = split_children(pending.pop())
        owned.extend(children.owned)
        nested.extend(children.nested)
        pending.extend(children.owned)
    return Ownership(owned=tuple(owned), nested=tuple(nested))


def weigh_decision(node: ast.AST) -> int:
    if isinstance(node, BRANCHES):
        return 1
    if isinstance(node, ast.BoolOp):
        return len(node.values) - 1
    if isinstance(node, ast.comprehension):
        return len(node.ifs)
    return 0


def count_cyclomatic(owned: Sequence[ast.AST]) -> int:
    return 1 + sum(map(weigh_decision, owned))


def pick_receiver_attributes(owned: Sequence[ast.AST], receiver: str) -> Iterator[ast.Attribute]:
    attributes = (node for node in owned if isinstance(node, ast.Attribute))
    return (
        attribute
        for attribute in attributes
        if isinstance(attribute.value, ast.Name) and attribute.value.id == receiver
    )


def count_self_fields(owned: Sequence[ast.AST], receiver: str | None) -> int:
    if receiver is None:
        return 0

    called = {id(node.func) for node in owned if isinstance(node, ast.Call)}
    augmented = {id(node.target) for node in owned if isinstance(node, ast.AugAssign)}
    reads = {
        attribute.attr
        for attribute in pick_receiver_attributes(owned, receiver)
        if id(attribute) in augmented
        or (isinstance(attribute.ctx, ast.Load) and id(attribute) not in called)
    }
    return len(reads)


def count_parameters(arguments: ast.arguments) -> int:
    positional = len(arguments.posonlyargs) + len(arguments.args)
    named = len(arguments.kwonlyargs)
    variadic = sum(item is not None for item in (arguments.vararg, arguments.kwarg))
    return positional + named + variadic
