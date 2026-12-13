"""Detectors for abstractions that do not pay rent: lonely bases and Protocols, thin wrappers."""

import ast
import itertools
from dataclasses import dataclass
from typing import TYPE_CHECKING

from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.scope import check_named, list_parameters
from radaway_radengine.detectors.domain import Finding

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_radengine.corpus.domain import CallSite, ClassInfo, Corpus, FunctionInfo
    from radaway_radengine.detectors.domain import Limits


STATE_INITIALIZERS = frozenset(('__init__', '__post_init__', '__new__', 'setUp'))


ABSTRACT_BASES = frozenset(('ABC', 'ABCMeta'))
ABSTRACT_MARK = 'abstractmethod'


PREDICATE_PREFIXES = ('is_', 'has_', 'can_', 'should_')


def check_abstract(info: ClassInfo) -> bool:
    decorators = itertools.chain.from_iterable(node.decorator_list for node in info.method_nodes)
    marked = any(ast.unparse(decorator).endswith(ABSTRACT_MARK) for decorator in decorators)
    return marked or not ABSTRACT_BASES.isdisjoint(info.base_names)


@dataclass(frozen=True, slots=True, kw_only=True)
class LonelyAbstractions:
    limits: Limits

    name: str = 'lonely-abstraction'
    principle: Principle = Principle.YAGNI

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        for info in corpus.code_classes:
            inspect = self.inspect_protocol if info.is_protocol else self.inspect_base
            yield from inspect(info, corpus.classes)

    def inspect_protocol(
        self, protocol: ClassInfo, classes: Sequence[ClassInfo]
    ) -> Iterator[Finding]:
        required = protocol.member_names
        implementers = tuple(
            info for info in classes if not info.is_protocol and required <= info.member_names
        )
        production = tuple(info for info in implementers if not info.source.is_test)
        faked = len(implementers) > len(production)
        if not required or faked or len(production) > 1:
            return
        summary = f'Protocol {protocol.name} has {len(production)} implementation and no test fake'
        yield Finding(
            detector=self.name,
            summary=summary,
            measure=len(production),
            sites=(protocol.site,),
        )

    def inspect_base(self, base: ClassInfo, classes: Sequence[ClassInfo]) -> Iterator[Finding]:
        children = tuple(info for info in classes if base.name in info.base_names)
        if len(children) > 1:
            return

        if not check_abstract(base):
            return

        summary = f'abstract base {base.name} has {len(children)} subclass'
        yield Finding(
            detector=self.name, summary=summary, measure=len(children), sites=(base.site,)
        )


def count_lines(statements: Sequence[ast.stmt]) -> int:
    if not statements:
        return 0
    last = statements[-1]
    return (last.end_lineno or last.lineno) - statements[0].lineno + 1


def read_single_return(statements: Sequence[ast.stmt]) -> ast.expr | None:
    if len(statements) != 1:
        return None
    only = statements[0]
    return only.value if isinstance(only, ast.Return) else None


@dataclass(frozen=True, slots=True, kw_only=True)
class Wrapper:
    function: FunctionInfo
    callers: Sequence[CallSite] = ()
    limits: Limits

    @property
    def returned(self) -> ast.expr | None:
        return read_single_return(self.function.statements)

    def check_receiver(self) -> bool:
        returned = self.returned
        method = returned.func if isinstance(returned, ast.Call) else None
        receiver = method.value if isinstance(method, ast.Attribute) else None
        parameters = list_parameters(self.function.node.args)
        return isinstance(receiver, ast.Name) and receiver.id in parameters

    def check_predicate(self) -> bool:
        returns = self.function.node.returns
        boolean = check_named(returns, 'bool')
        return boolean or self.function.node.name.startswith(PREDICATE_PREFIXES)

    def check_lone_guard(self) -> bool:
        guarded = len(self.callers) == 1 and self.callers[0].in_condition
        short = count_lines(self.function.statements) <= self.limits.helper_lines
        return guarded and short and self.check_predicate()

    def judge(self, detector: str) -> Iterator[Finding]:
        if not self.function.is_plain:
            return
        name = self.function.qualified_name
        sites = (self.function.site,)
        callers = len(self.callers)
        renamed = self.check_receiver() or isinstance(self.returned, ast.JoinedStr)
        if renamed and 1 <= callers <= self.limits.wrapper_callers:
            summary = f'{name} renames one expression for {callers} caller(s): inline it'
            yield Finding(detector=detector, summary=summary, measure=callers, sites=sites)
            return

        if self.check_lone_guard():
            summary = f'{name} is a predicate extracted for one if: invert and guard inline'
            yield Finding(detector=detector, summary=summary, measure=1, sites=sites)


@dataclass(frozen=True, slots=True, kw_only=True)
class ThinWrappers:
    limits: Limits

    name: str = 'thin-wrapper'
    principle: Principle = Principle.YAGNI

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        for function in corpus.code_functions:
            callers = corpus.calls.get(function.node.name, ())
            wrapper = Wrapper(function=function, callers=callers, limits=self.limits)
            yield from wrapper.judge(self.name)
