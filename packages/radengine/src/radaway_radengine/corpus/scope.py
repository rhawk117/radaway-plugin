"""Scope-aware walking over the standard ast: never descends into nested definitions."""

import ast
import itertools
from typing import TYPE_CHECKING, TypeIs

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

type FunctionNode = ast.FunctionDef | ast.AsyncFunctionDef

SCOPE_BREAKERS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
RECEIVER_NAMES = frozenset(('self', 'cls'))
RECEIVER_LENGTH = 3
CHEAP_BUILTINS = frozenset((
    'len',
    'bool',
    'isinstance',
    'issubclass',
    'int',
    'str',
    'float',
    'callable',
    'type',
))


def check_function_node(node: ast.AST) -> TypeIs[FunctionNode]:
    return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))


def match_receiver(receiver: str, owner: ast.ClassDef | None) -> bool:
    plain = receiver.replace('_', '').lower()
    if not owner or len(plain) < RECEIVER_LENGTH:
        return False
    return owner.name.lower().endswith(plain)


def check_named(node: ast.AST | None, name: str) -> bool:
    return isinstance(node, ast.Name) and node.id == name


def walk_statements(statements: Sequence[ast.AST]) -> Iterator[ast.AST]:
    pending = list(statements)
    while pending:
        node = pending.pop()
        yield node
        if not isinstance(node, SCOPE_BREAKERS):
            pending.extend(ast.iter_child_nodes(node))


def map_parents(nodes: Iterable[ast.AST]) -> dict[ast.AST, ast.AST]:
    parents: dict[ast.AST, ast.AST] = {}
    scoped = (node for node in nodes if not isinstance(node, SCOPE_BREAKERS))
    for node in scoped:
        parents.update((child, node) for child in ast.iter_child_nodes(node))
    return parents


def read_statements(body: Sequence[ast.stmt]) -> list[ast.stmt]:
    first = body[0]
    opening = first.value if isinstance(first, ast.Expr) else None
    documented = isinstance(opening, ast.Constant) and isinstance(opening.value, str)
    start = 1 if documented else 0
    return list(body[start:])


def list_positional(arguments: ast.arguments) -> list[str]:
    names = [arg.arg for arg in itertools.chain(arguments.posonlyargs, arguments.args)]
    receiver = RECEIVER_NAMES.intersection(names[:1])
    return names[1:] if receiver else names


def list_parameters(arguments: ast.arguments) -> list[str]:
    names = list_positional(arguments)
    names.extend(arg.arg for arg in arguments.kwonlyargs)
    return names


def list_defaulted(arguments: ast.arguments) -> set[str]:
    positional = list_positional(arguments)
    first_defaulted = len(positional) - len(arguments.defaults)
    trailing = positional[first_defaulted:]
    pairs = zip(arguments.kwonlyargs, arguments.kw_defaults, strict=True)
    keyword_only = (arg.arg for arg, default in pairs if default)
    return set(itertools.chain(trailing, keyword_only))


def read_tail_name(expression: ast.expr) -> str:
    target = expression.value if isinstance(expression, ast.Subscript) else expression
    if isinstance(target, ast.Name):
        return target.id

    if isinstance(target, ast.Attribute):
        return target.attr

    if isinstance(target, ast.Call):
        return ast.unparse(target.func)

    return ''


def check_dunder(name: str) -> bool:
    return name.startswith('__') and name.endswith('__')


def list_calls(expression: ast.AST) -> Sequence[ast.Call]:
    return tuple(node for node in ast.walk(expression) if isinstance(node, ast.Call))
