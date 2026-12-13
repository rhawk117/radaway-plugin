"""Detector for functions that are scripts: steps threaded through single-use locals."""

import ast
import itertools
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.scope import walk_statements
from radaway_radengine.detectors.domain import Finding

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_radengine.corpus.domain import Corpus, FunctionInfo
    from radaway_radengine.detectors.domain import Limits


ONCE = 1


@dataclass(frozen=True, slots=True, kw_only=True)
class LocalUsage:
    assigned: Counter[str]
    loaded: Counter[str]

    @property
    def single_use(self) -> list[str]:
        once = tuple(name for name, count in self.assigned.items() if count == ONCE)
        return sorted(name for name in once if self.loaded[name] == ONCE)


def read_assigned_names(node: ast.AST) -> Sequence[str]:
    if isinstance(node, ast.Assign):
        return tuple(target.id for target in node.targets if isinstance(target, ast.Name))

    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return (node.target.id,)

    return ()


def read_loaded_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
        return node.id
    return None


def measure_locals(body: Sequence[ast.stmt]) -> LocalUsage:
    nodes = tuple(walk_statements(body))
    assigned = itertools.chain.from_iterable(map(read_assigned_names, nodes))
    loaded = filter(None, map(read_loaded_name, nodes))
    return LocalUsage(assigned=Counter(assigned), loaded=Counter(loaded))


@dataclass(frozen=True, slots=True, kw_only=True)
class ScriptFunctions:
    limits: Limits

    name: str = 'script-function'
    principle: Principle = Principle.SINGLE_RESPONSIBILITY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        yield from filter(None, map(self.inspect_function, corpus.code_functions))

    def inspect_function(self, function: FunctionInfo) -> Finding | None:
        statements = function.statements
        if len(statements) < self.limits.script_statements:
            return None
        threaded = measure_locals(function.node.body).single_use
        if len(threaded) < self.limits.script_locals:
            return None
        summary = (
            f'{function.qualified_name} threads {len(threaded)} single-use locals '
            f'({", ".join(threaded)}) through {len(statements)} statements: '
            f'a script, not a design; give the steps a type that owns them'
        )
        return Finding(
            detector=self.name,
            summary=summary,
            measure=len(threaded),
            sites=(function.site,),
        )
