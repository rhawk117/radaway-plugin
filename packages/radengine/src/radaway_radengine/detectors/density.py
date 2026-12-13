"""Detectors for guard ordering, line density and comment load."""

import ast
import io
import itertools
import operator
import re
import tokenize
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeGuard

from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.domain import Site
from radaway_radengine.corpus.scope import CHEAP_BUILTINS, list_calls, read_tail_name
from radaway_radengine.detectors.domain import Finding

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_radengine.corpus.domain import Corpus, FunctionInfo, SourceFile
    from radaway_radengine.detectors.domain import Limits


TERMS = (
    ast.Name,
    ast.Constant,
    ast.Attribute,
    ast.FormattedValue,
    ast.JoinedStr,
    ast.Tuple,
    ast.List,
    ast.Set,
    ast.Dict,
    ast.Starred,
)


GUARD_PAIR = 2
CHECK_COSTLY_FIRST = operator.attrgetter('is_costly_first')
CHECK_MOVABLE = operator.attrgetter('is_movable')
INVERTED_PAIR = 1
DIRECTIVE_PREFIXES = ('#!', '# type:', '# noqa', '# pragma', '# -*-')
SCRIPT_METADATA = re.compile(r'(?m)^# /// [a-zA-Z0-9-]+$\n(?:^#(?: .*)?$\n)*^# ///$')


LAYOUT_TOKENS = frozenset((
    tokenize.COMMENT,
    tokenize.NL,
    tokenize.NEWLINE,
    tokenize.INDENT,
    tokenize.DEDENT,
    tokenize.ENDMARKER,
))


def check_guard(statement: ast.If) -> bool:
    exits = isinstance(statement.body[-1], ast.Return | ast.Raise)
    return exits and not statement.orelse


def list_read_names(node: ast.AST) -> set[str]:
    return {name.id for name in ast.walk(node) if isinstance(name, ast.Name)}


def check_changing(node: ast.AST) -> bool:
    if isinstance(node, ast.Name | ast.Attribute | ast.Subscript):
        return isinstance(node.ctx, ast.Store | ast.Del)

    return isinstance(node, ast.Expr)


def list_changed_names(node: ast.AST) -> set[str]:
    changing = filter(check_changing, ast.walk(node))
    named = map(list_read_names, changing)
    return set(itertools.chain.from_iterable(named))


@dataclass(slots=True, kw_only=True, frozen=True)
class GuardPair:
    earlier: ast.If
    later: ast.If
    between: Sequence[ast.stmt] = ()

    @property
    def is_costly_first(self) -> bool:
        called = {read_tail_name(call.func) for call in list_calls(self.earlier.test)}
        if list_calls(self.later.test):
            return False

        return bool(called.difference(CHEAP_BUILTINS))

    @property
    def is_movable(self) -> bool:
        changed = map(list_changed_names, (self.earlier.test, *self.between))
        needed = list_read_names(self.later.test)
        return needed.isdisjoint(itertools.chain.from_iterable(changed))


def build_guard_pair(statements: Sequence[ast.stmt], earlier: ast.If, later: ast.If) -> GuardPair:
    between = (item for item in statements if earlier.lineno < item.lineno < later.lineno)
    return GuardPair(earlier=earlier, later=later, between=tuple(between))


def list_guard_pairs(statements: Sequence[ast.stmt]) -> Iterator[GuardPair]:
    branches = (statement for statement in statements if isinstance(statement, ast.If))
    pairs = itertools.combinations(filter(check_guard, branches), GUARD_PAIR)
    return (build_guard_pair(statements, earlier, later) for earlier, later in pairs)


@dataclass(frozen=True, slots=True, kw_only=True)
class CostlyGuardFirst:
    limits: Limits

    name: str = 'costly-guard-first'
    principle: Principle = Principle.FAIL_FAST

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        yield from filter(None, map(self.inspect_function, corpus.code_functions))

    def inspect_function(self, function: FunctionInfo) -> Finding | None:
        costly = filter(CHECK_COSTLY_FIRST, list_guard_pairs(function.statements))
        inverted = next(filter(CHECK_MOVABLE, costly), None)
        return self.describe_pair(function, inverted) if inverted else None

    def describe_pair(self, function: FunctionInfo, pair: GuardPair) -> Finding:
        summary = (
            f'{function.qualified_name} runs the costly guard on line {pair.earlier.lineno} '
            f'before the cheap one on line {pair.later.lineno}'
        )
        return Finding(
            detector=self.name, summary=summary, measure=INVERTED_PAIR, sites=(function.site,)
        )


def check_counted_expression(node: ast.AST) -> TypeGuard[ast.expr]:
    if not isinstance(node, ast.expr) or isinstance(node, TERMS):
        return False

    return node.lineno == node.end_lineno


def count_expressions(tree: ast.Module) -> Counter[int]:
    expressions = filter(check_counted_expression, ast.walk(tree))
    return Counter(node.lineno for node in expressions)


@dataclass(frozen=True, slots=True, kw_only=True)
class DenseLines:
    limits: Limits

    name: str = 'dense-line'
    principle: Principle = Principle.KISS

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        return filter(None, map(self.inspect_source, corpus.code_files))

    def inspect_source(self, source: SourceFile) -> Finding | None:
        limit = self.limits.line_expressions
        counted = count_expressions(source.tree).items()
        dense = {line: count for line, count in counted if count > limit}
        if not dense:
            return None
        sites = tuple(Site(file=source.path, line=line) for line in sorted(dense))
        worst = max(dense.values())
        return Finding(
            detector=self.name,
            summary=f'{source.path}: {len(dense)} lines hold more than {limit} expressions each',
            measure=worst,
            sites=sites,
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentCount:
    comments: int
    code_lines: int


def check_remark(token: tokenize.TokenInfo) -> bool:
    comment = token.type == tokenize.COMMENT
    return comment and not token.string.startswith(DIRECTIVE_PREFIXES)


def read_block_lines(text: str, block: re.Match[str]) -> range:
    first = text.count('\n', 0, block.start())
    last = text.count('\n', 0, block.end())
    return range(first + 1, last + 2)


def list_metadata_lines(text: str) -> set[int]:
    blocks = SCRIPT_METADATA.finditer(text)
    lines = (read_block_lines(text, block) for block in blocks)
    return set(itertools.chain.from_iterable(lines))


def read_row(position: tuple[int, int]) -> int:
    row, _ = position
    return row


def count_comments(text: str) -> CommentCount:
    reader = io.StringIO(text)
    tokens = tuple(tokenize.generate_tokens(reader.readline))
    code_lines = {read_row(token.start) for token in tokens if token.type not in LAYOUT_TOKENS}
    metadata = list_metadata_lines(text)
    remarks = (token for token in tokens if read_row(token.start) not in metadata)
    comments = sum(map(check_remark, remarks))
    return CommentCount(comments=comments, code_lines=len(code_lines))


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentLoad:
    limits: Limits

    name: str = 'comment-load'
    principle: Principle = Principle.INTENTION_REVEALING_NAMES

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        return filter(None, map(self.inspect_source, corpus.code_files))

    def inspect_source(self, source: SourceFile) -> Finding | None:
        counted = count_comments(source.text)
        if not counted.comments:
            return None
        summary = f'{source.path}: {counted.comments} comments over {counted.code_lines} code lines'
        sites = (Site(file=source.path),)
        return Finding(detector=self.name, summary=summary, measure=counted.comments, sites=sites)
