"""Measures every judged function of one source file: lines, branches and inputs."""

import ast
import re
from dataclasses import dataclass, field
from itertools import chain
from operator import attrgetter
from typing import TYPE_CHECKING

from radaway_core.lines import check_code_line

from radaway_test_burden.burden import Subject, count_seams, find_module_names, weigh_bits
from radaway_test_burden.counts import (
    DEFINITIONS,
    count_cyclomatic,
    count_parameters,
    count_self_fields,
    split_function,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator, Mapping, Sequence

    from radaway_test_burden.counts import FunctionNode

LINE_BREAK = re.compile(r'\r\n|\r|\n')
CONTAINERS = (ast.stmt, ast.excepthandler, ast.match_case)


@dataclass(frozen=True, slots=True, kw_only=True)
class FunctionMeasure:
    path: str
    name: str
    first: int
    last: int
    code_lines: int
    cyclomatic: int
    parameters: int
    self_fields: int
    burden_bits: float
    seams: int

    @property
    def inputs(self) -> int:
        return self.parameters + self.self_fields


@dataclass(frozen=True, slots=True, kw_only=True)
class Scope:
    owner: ast.AST
    prefix: str = ''
    receiver: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Source:
    path: str
    lines: Mapping[int, str] = field(default_factory=dict)
    names: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True, kw_only=True)
class Placed:
    function: FunctionNode
    scope: Scope
    receiver: str | None


def find_first_line(node: FunctionNode) -> int:
    decorators = map(attrgetter('lineno'), node.decorator_list)
    return min(decorators, default=node.lineno)


def find_last_line(node: FunctionNode) -> int:
    return node.end_lineno or node.lineno


def find_span(node: FunctionNode) -> range:
    return range(find_first_line(node), find_last_line(node) + 1)


def name_decorator(decorator: ast.expr) -> str:
    if isinstance(decorator, ast.Name):
        return decorator.id

    if isinstance(decorator, ast.Attribute):
        return decorator.attr

    return ''


def has_decorator(decorators: Sequence[ast.expr], name: str) -> bool:
    return name in map(name_decorator, decorators)


def check_stub_statement(statement: ast.stmt) -> bool:
    if isinstance(statement, ast.Pass):
        return True

    if not isinstance(statement, ast.Expr):
        return False

    value = statement.value
    return isinstance(value, ast.Constant) and (
        value.value is Ellipsis or isinstance(value.value, str)
    )


def check_judged(function: FunctionNode) -> bool:
    if has_decorator(function.decorator_list, 'overload'):
        return False

    return not all(map(check_stub_statement, function.body))


def pick_receiver(function: FunctionNode, scope: Scope) -> str | None:
    if isinstance(scope.owner, ast.ClassDef):
        first = next(chain(function.args.posonlyargs, function.args.args), None)
        if first is None or has_decorator(function.decorator_list, 'staticmethod'):
            return None

        return first.arg

    arguments = function.args
    singles = chain(arguments.posonlyargs, arguments.args, arguments.kwonlyargs)
    variadic = filter(None, (arguments.vararg, arguments.kwarg))
    own = {argument.arg for argument in chain(singles, variadic)}
    return None if scope.receiver in own else scope.receiver


def enter_scope(node: ast.AST, scope: Scope) -> Scope:
    if isinstance(node, ast.ClassDef):
        return Scope(owner=node, prefix=f'{scope.prefix}{node.name}.')

    if isinstance(node, DEFINITIONS):
        prefix = f'{scope.prefix}{node.name}.'
        return Scope(owner=node, prefix=prefix, receiver=pick_receiver(node, scope))

    return Scope(owner=scope.owner, prefix=scope.prefix, receiver=scope.receiver)


def iter_functions(tree: ast.Module) -> Iterator[Placed]:
    pending: list[tuple[ast.AST, Scope]] = [(tree, Scope(owner=tree))]
    while pending:
        node, scope = pending.pop()
        inner = enter_scope(node, scope)
        if isinstance(node, DEFINITIONS):
            yield Placed(function=node, scope=scope, receiver=inner.receiver)

        children = tuple(
            child for child in ast.iter_child_nodes(node) if isinstance(child, CONTAINERS)
        )
        pending.extend((child, inner) for child in reversed(children))


def count_span_code_lines(lines: Mapping[int, str], span: range, skipped: Collection[int]) -> int:
    kept = (lines[number] for number in span if number not in skipped)
    return sum(map(check_code_line, kept))


def find_nested_lines(nested: Sequence[FunctionNode]) -> set[int]:
    spans = map(find_span, nested)
    return set(chain.from_iterable(spans))


def count_receiver_parameter(placed: Placed) -> int:
    is_method = isinstance(placed.scope.owner, ast.ClassDef)
    return int(is_method and placed.receiver is not None)


def measure_placed(placed: Placed, source: Source) -> FunctionMeasure:
    function = placed.function
    ownership = split_function(function)
    skipped = find_nested_lines(ownership.nested)
    span = find_span(function)
    self_fields = count_self_fields(ownership.owned, placed.receiver)
    subject = Subject(
        function=function,
        owned=ownership.owned,
        skipped=count_receiver_parameter(placed),
        self_fields=self_fields,
        names=source.names,
    )
    return FunctionMeasure(
        path=source.path,
        name=f'{placed.scope.prefix}{function.name}',
        first=find_first_line(function),
        last=find_last_line(function),
        code_lines=count_span_code_lines(source.lines, span, skipped),
        cyclomatic=count_cyclomatic(ownership.owned),
        parameters=count_parameters(function.args) - count_receiver_parameter(placed),
        self_fields=self_fields,
        burden_bits=weigh_bits(subject),
        seams=count_seams(ownership.owned),
    )


def measure_source(source: str, path: str) -> Sequence[FunctionMeasure]:
    tree = ast.parse(source, filename=path)
    split = LINE_BREAK.split(source)
    lines = dict(enumerate(split, start=1))
    names = find_module_names(tree.body)
    context = Source(path=path, lines=lines, names=names)
    judged = (placed for placed in iter_functions(tree) if check_judged(placed.function))
    return tuple(measure_placed(placed, context) for placed in judged)
