"""Detector for a None test joined to another condition where plain truthiness says the same."""

import ast
import itertools
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.declared import build_type_index, check_none
from radaway_radengine.corpus.scope import read_tail_name, walk_statements
from radaway_radengine.detectors.domain import Finding

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_radengine.corpus.declared import DeclaredType, TypeIndex
    from radaway_radengine.corpus.domain import Corpus, FunctionInfo
    from radaway_radengine.detectors.domain import Limits

REDUNDANT_TEST = 1
LENGTH_CALLS = frozenset(('len',))
TRUTH_CALLS = frozenset(('bool', 'len'))
LENGTH_TYPE = 'int'
ARRAY_TYPES = frozenset(('ArrayLike', 'DataFrame', 'NDArray', 'Series', 'Tensor', 'ndarray'))


def check_same(left: ast.expr, right: ast.expr) -> bool:
    return ast.unparse(left) == ast.unparse(right)


def list_unwrapped(condition: ast.expr, calls: frozenset[str]) -> Sequence[ast.expr]:
    wrapped = isinstance(condition, ast.Call) and read_tail_name(condition.func) in calls
    return condition.args if wrapped else (condition,)


@dataclass(frozen=True, slots=True, kw_only=True)
class Relation:
    left: ast.expr
    operator: ast.cmpop
    right: ast.expr

    @property
    def empty_type(self) -> str:
        if not isinstance(self.right, ast.Constant) or check_none(self.right):
            return ''

        literal = self.right.value
        return '' if bool(literal) else type(literal).__name__


def read_relation(condition: ast.expr) -> Relation | None:
    if not isinstance(condition, ast.Compare):
        return None

    [operator, *_] = condition.ops
    [right, *_] = condition.comparators
    return Relation(left=condition.left, operator=operator, right=right)


@dataclass(frozen=True, slots=True, kw_only=True)
class NoneTest:
    subject: ast.expr
    negated: bool
    members: frozenset[str] = frozenset()
    companions: Sequence[ast.expr] = ()

    def check_about_subject(self, nodes: Sequence[ast.expr]) -> bool:
        return any(check_same(node, self.subject) for node in nodes)

    def check_truth_test(self, condition: ast.expr) -> bool:
        inverted = isinstance(condition, ast.UnaryOp) and isinstance(condition.op, ast.Not)
        if inverted is not self.negated:
            return False

        tested = condition.operand if isinstance(condition, ast.UnaryOp) else condition
        return self.check_about_subject(list_unwrapped(tested, TRUTH_CALLS))

    def check_length_test(self, relation: Relation) -> bool:
        empty = ast.Eq | ast.LtE if self.negated else ast.NotEq | ast.Gt
        if relation.empty_type != LENGTH_TYPE or not isinstance(relation.operator, empty):
            return False

        measured = list_unwrapped(relation.left, LENGTH_CALLS)
        return relation.left not in measured and self.check_about_subject(measured)

    def check_value_test(self, relation: Relation) -> bool:
        empty = ast.Eq if self.negated else ast.NotEq
        if not relation.empty_type or not isinstance(relation.operator, empty):
            return False

        declared = self.members.issubset((relation.empty_type,))
        return declared and check_same(relation.left, self.subject)

    def check_emptiness(self, condition: ast.expr) -> bool:
        relation = read_relation(condition)
        if not relation:
            return self.check_truth_test(condition)

        return self.check_length_test(relation) or self.check_value_test(relation)


@dataclass(frozen=True, slots=True, kw_only=True)
class FunctionTypes:
    index: TypeIndex
    known: Mapping[str, DeclaredType] = field(default_factory=dict)

    def read_none_test(self, joined: ast.BoolOp, position: int) -> NoneTest | None:
        negated = isinstance(joined.op, ast.Or)
        expected = ast.Is if negated else ast.IsNot
        relation = read_relation(joined.values[position])
        if not relation or not isinstance(relation.operator, expected):
            return None

        if not check_none(relation.right):
            return None

        return NoneTest(
            subject=relation.left,
            negated=negated,
            members=self.index.infer_type(relation.left, self.known).members,
            companions=joined.values[position + 1 :],
        )

    def list_joined_tests(self, joined: ast.BoolOp) -> Iterator[NoneTest]:
        tests = (self.read_none_test(joined, position) for position, _ in enumerate(joined.values))
        return (test for test in filter(None, tests) if test.companions)

    def list_tests(self, statements: Sequence[ast.stmt]) -> Iterator[NoneTest]:
        nodes = walk_statements(statements)
        joined = (node for node in nodes if isinstance(node, ast.BoolOp))
        return itertools.chain.from_iterable(map(self.list_joined_tests, joined))

    def check_redundant(self, test: NoneTest) -> bool:
        members = test.members
        if not ARRAY_TYPES.isdisjoint(members):
            return False

        if members and all(map(self.index.lineage.check_always_truthy, members)):
            return True

        return any(map(test.check_emptiness, test.companions))


@dataclass(frozen=True, slots=True, kw_only=True)
class DefensiveNones:
    limits: Limits

    name: str = 'defensive-none'
    principle: Principle = Principle.DRY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        index = build_type_index(corpus)
        for function in corpus.code_functions:
            types = FunctionTypes(index=index, known=index.infer_locals(function))
            redundant = filter(types.check_redundant, types.list_tests(function.statements))
            yield from (self.describe_test(function, test.subject) for test in redundant)

    def describe_test(self, function: FunctionInfo, subject: ast.expr) -> Finding:
        summary = (
            f'{function.qualified_name} tests {ast.unparse(subject)} against None on line '
            f'{subject.lineno}, where its truthiness gives the same answer'
        )
        return Finding(
            detector=self.name,
            summary=summary,
            measure=REDUNDANT_TEST,
            sites=(function.source.locate_node(subject),),
        )
