"""Detectors for guard ordering, line density and comment load."""

import ast
import io
import itertools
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
    from collections.abc import Iterator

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


@dataclass(slots=True, kw_only=True, frozen=True)
class GuardPair:
    earlier: ast.If
    later: ast.If

    @property
    def is_inverted(self) -> bool:
        called = tuple(read_tail_name(call.func) for call in list_calls(self.earlier.test))
        costly = any(name not in CHEAP_BUILTINS for name in called)
        return costly and not list_calls(self.later.test)


@dataclass(frozen=True, slots=True, kw_only=True)
class CostlyGuardFirst:
    limits: Limits

    name: str = 'costly-guard-first'
    principle: Principle = Principle.FAIL_FAST

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        yield from filter(None, map(self.inspect_function, corpus.code_functions))

    def inspect_function(self, function: FunctionInfo) -> Finding | None:
        guards = tuple(
            statement
            for statement in function.statements
            if isinstance(statement, ast.If) and check_guard(statement)
        )
        pairs = tuple(
            GuardPair(earlier=earlier, later=later)
            for earlier, later in itertools.combinations(guards, GUARD_PAIR)
        )
        inverted = next((pair for pair in pairs if pair.is_inverted), None)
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
