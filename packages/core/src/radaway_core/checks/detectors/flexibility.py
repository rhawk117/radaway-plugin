"""Detectors for flexibility nobody uses and parameters that only pass through."""

import ast
import itertools
from collections import Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.checks.detectors.domain import Finding
from radaway_core.checks.taxonomy import Principle
from radaway_core.source.scope import (
    list_defaulted,
    list_positional,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_core.checks.detectors.domain import Limits
    from radaway_core.source.domain import CallSite, Corpus, FunctionInfo


UNIQUE = 1
ARGUMENT_JOIN = ', '

type Arguments = dict[str, ast.expr]


def check_plain_call(call: ast.Call) -> bool:
    starred = any(isinstance(argument, ast.Starred) for argument in call.args)
    spread = any(keyword.arg is None for keyword in call.keywords)
    return not (starred or spread)


def read_passed_arguments(call: ast.Call, positional: Sequence[str]) -> Arguments:
    by_position = dict(zip(positional, call.args, strict=False))
    by_name = {keyword.arg: keyword.value for keyword in call.keywords if keyword.arg is not None}
    return {**by_position, **by_name}


type ImportedModules = Mapping[str, Mapping[str, str]]


def check_foreign_call(site: CallSite, module: str, imported: ImportedModules) -> bool:
    func = site.node.func
    receiver = func.value if isinstance(func, ast.Attribute) else None
    if not isinstance(receiver, ast.Name):
        return False

    return imported[site.source.path].get(receiver.id, module) != module


def select_candidates(corpus: Corpus) -> Sequence[FunctionInfo]:
    definitions = Counter(function.node.name for function in corpus.functions)
    return tuple(
        function
        for function in corpus.code_functions
        if definitions[function.node.name] == UNIQUE and function.is_plain
    )


def read_fixed_argument(parameter: str, passed: Sequence[Arguments]) -> str | None:
    given = tuple(arguments.get(parameter) for arguments in passed)
    values = {ast.unparse(value) for value in given if value}
    constant = all(isinstance(value, ast.Constant) for value in given)
    if len(values) != UNIQUE or not constant:
        return None
    [value] = values
    return f'{parameter}={value}'


def find_fixed_arguments(parameters: Sequence[str], passed: Sequence[Arguments]) -> Iterator[str]:
    fixed = map(read_fixed_argument, parameters, itertools.repeat(passed))
    return filter(None, fixed)


@dataclass(frozen=True, slots=True, kw_only=True)
class CallerEvidence:
    function: FunctionInfo
    passed: Sequence[Arguments] = ()

    @property
    def callers(self) -> int:
        return len(self.passed)

    @property
    def unset(self) -> list[str]:
        defaulted = list_defaulted(self.function.node.args)
        given = tuple(
            name for name in defaulted if any(name in arguments for arguments in self.passed)
        )
        return sorted(defaulted.difference(given))

    @property
    def fixed(self) -> list[str]:
        return sorted(find_fixed_arguments(self.function.parameters, self.passed))

    def describe_unset(self, detector: str) -> Iterator[Finding]:
        unset = self.unset
        if not unset:
            return
        summary = (
            f'{self.function.qualified_name}: options {unset} '
            f'are never set by any of {self.callers} callers'
        )
        yield Finding(
            detector=detector, summary=summary, measure=len(unset), sites=(self.function.site,)
        )

    def describe_fixed(self, detector: str) -> Iterator[Finding]:
        fixed = self.fixed
        if not fixed or self.callers <= UNIQUE:
            return
        summary = (
            f'{self.function.qualified_name}: every one of {self.callers} callers '
            f'passes {ARGUMENT_JOIN.join(fixed)}'
        )
        yield Finding(
            detector=detector, summary=summary, measure=len(fixed), sites=(self.function.site,)
        )


def gather_caller_evidence(function: FunctionInfo, calls: Sequence[CallSite]) -> CallerEvidence:
    positional = list_positional(function.node.args)
    passed = tuple(read_passed_arguments(site.node, positional) for site in calls)
    return CallerEvidence(function=function, passed=passed)


@dataclass(frozen=True, slots=True, kw_only=True)
class CallerIndex:
    corpus: Corpus
    imported: ImportedModules = field(default_factory=dict)

    def list_local_calls(self, function: FunctionInfo) -> Sequence[CallSite]:
        sites = self.corpus.calls.get(function.node.name, ())
        module = function.source.module
        plain = (site for site in sites if check_plain_call(site.node))
        return tuple(site for site in plain if not check_foreign_call(site, module, self.imported))

    def gather_evidence(self, function: FunctionInfo) -> CallerEvidence:
        return gather_caller_evidence(function, self.list_local_calls(function))


@dataclass(frozen=True, slots=True, kw_only=True)
class DeadFlexibility:
    limits: Limits

    name: str = 'dead-flexibility'
    principle: Principle = Principle.YAGNI

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        imported = {source.path: source.imported_modules for source in corpus.files}
        callers = CallerIndex(corpus=corpus, imported=imported)
        evidence = map(callers.gather_evidence, select_candidates(corpus))
        called = (found for found in evidence if found.passed)
        return itertools.chain.from_iterable(map(self.inspect_evidence, called))

    def inspect_evidence(self, evidence: CallerEvidence) -> Iterator[Finding]:
        yield from evidence.describe_unset(self.name)
        yield from evidence.describe_fixed(self.name)
