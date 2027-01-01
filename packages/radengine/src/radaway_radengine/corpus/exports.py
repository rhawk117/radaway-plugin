"""Which files only pass names on: imports, a docstring and an __all__ list, and no other code."""

import ast
import itertools
from typing import TYPE_CHECKING

from radaway_radengine.corpus.scope import check_named

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

EXPORT_LIST = '__all__'


def list_assigned(node: ast.stmt) -> Sequence[ast.expr]:
    if isinstance(node, ast.Assign):
        return node.targets

    return (node.target,) if isinstance(node, ast.AugAssign | ast.AnnAssign) else ()


def check_export_statement(node: ast.stmt) -> bool:
    if isinstance(node, ast.Import | ast.ImportFrom):
        return True

    if isinstance(node, ast.Expr):
        return isinstance(node.value, ast.Constant)

    return any(check_named(target, EXPORT_LIST) for target in list_assigned(node))


def list_branches(node: ast.stmt) -> Iterable[ast.stmt]:
    return itertools.chain(node.body, node.orelse) if isinstance(node, ast.If) else (node,)


def check_export_only(body: Sequence[ast.stmt]) -> bool:
    statements = itertools.chain.from_iterable(map(list_branches, body))
    return all(map(check_export_statement, statements))
