"""Detects functions and loops that share one shape once their names are set aside."""

import ast
import hashlib
import itertools
import operator
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.checks.detectors.domain import Finding, keep_crowded
from radaway_core.checks.taxonomy import Principle
from radaway_core.source.scope import list_calls, walk_statements
from radaway_core.util.grouping import group_by, group_pairs

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_core.checks.detectors.domain import Limits
    from radaway_core.source.domain import Corpus, FunctionInfo, Site

NAME_JOIN = ', '
WORD_SEPARATOR = ' '
SHARED = 2
LOOP_TYPES = (ast.For, ast.AsyncFor, ast.While)
FINGERPRINT_KEY = operator.attrgetter('fingerprint')
SITE_PART = operator.attrgetter('site')
QUALIFIED_NAME_PART = operator.attrgetter('qualified_name')

type LoopNode = ast.For | ast.AsyncFor | ast.While


def read_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.arg):
        return node.arg

    return None


def read_token(node: ast.AST, aliases: dict[str, str]) -> str:
    if (identifier := read_name(node)) is not None:
        return aliases.setdefault(identifier, f'name{len(aliases)}')

    if isinstance(node, ast.Attribute):
        return f'.{node.attr}'

    if isinstance(node, ast.Constant):
        return type(node.value).__name__

    return type(node).__name__


def read_loop_token(node: ast.AST, aliases: dict[str, str], called: set[ast.expr]) -> str:
    if isinstance(node, ast.Attribute) and node not in called:
        return '.field'

    return read_token(node, aliases)


@dataclass(frozen=True, slots=True, kw_only=True)
class LoopShape:
    function: FunctionInfo
    node: LoopNode

    @property
    def fingerprint(self) -> str:
        called = {call.func for call in list_calls(self.node)}
        aliases: dict[str, str] = {}
        nodes = walk_statements((self.node,))
        tokens = ' '.join(read_loop_token(node, aliases, called) for node in nodes)
        return hashlib.sha256(tokens.encode()).hexdigest()

    @property
    def site(self) -> Site:
        return self.function.source.locate_node(self.node)


def list_loop_shapes(function: FunctionInfo) -> Sequence[LoopShape]:
    loops = tuple(
        node for node in walk_statements(function.statements) if isinstance(node, LOOP_TYPES)
    )
    return tuple(LoopShape(function=function, node=loop) for loop in loops)


def fingerprint_statements(statements: Sequence[ast.stmt]) -> str:
    aliases: dict[str, str] = {}
    tokens = WORD_SEPARATOR.join(read_token(node, aliases) for node in walk_statements(statements))
    return hashlib.sha256(tokens.encode()).hexdigest()


@dataclass(frozen=True, slots=True, kw_only=True)
class StructuralClones:
    limits: Limits

    name: str = 'structural-clone'
    principle: Principle = Principle.DRY

    def group_clones(self, functions: Sequence[FunctionInfo]) -> Sequence[Sequence[FunctionInfo]]:
        least = self.limits.clone_statements
        fingerprinted = (
            (fingerprint_statements(function.statements), function)
            for function in functions
            if len(function.statements) >= least
        )
        grouped = group_pairs(fingerprinted)
        return tuple(keep_crowded(grouped, SHARED).values())

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        cloned = self.group_clones(corpus.functions)
        yield from map(self.describe_clones, cloned)
        functions = itertools.chain.from_iterable(cloned)
        reported = {function.qualified_name for function in functions}
        yield from self.find_loop_clones(corpus, reported)

    def find_loop_clones(self, corpus: Corpus, reported: set[str]) -> Iterator[Finding]:
        candidates = (
            function for function in corpus.functions if function.qualified_name not in reported
        )
        shapes = itertools.chain.from_iterable(map(list_loop_shapes, candidates))
        least = self.limits.clone_loop_statements
        sized = (shape for shape in shapes if len(shape.node.body) >= least)
        cloned = keep_crowded(group_by(sized, FINGERPRINT_KEY), SHARED).values()
        return map(self.describe_loop_clones, cloned)

    def describe_loop_clones(self, shapes: Sequence[LoopShape]) -> Finding:
        names = NAME_JOIN.join(shape.function.qualified_name for shape in shapes)
        summary = f'{len(shapes)} loops share one shape modulo names and fields: {names}'
        sites = tuple(map(SITE_PART, shapes))
        return Finding(detector=self.name, summary=summary, measure=len(shapes), sites=sites)

    def describe_clones(self, functions: Sequence[FunctionInfo]) -> Finding:
        names = NAME_JOIN.join(map(QUALIFIED_NAME_PART, functions))
        summary = f'{len(functions)} functions share one body modulo names: {names}'
        sites = tuple(map(SITE_PART, functions))
        return Finding(detector=self.name, summary=summary, measure=len(functions), sites=sites)
