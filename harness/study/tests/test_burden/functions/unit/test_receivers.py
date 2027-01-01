"""A def under a block of a class body is a method, and a shadowed receiver reads nothing."""

from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING, Literal

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_study.test_burden.functions import measure_source

if TYPE_CHECKING:
    from collections.abc import Sequence

type Kind = Literal['method', 'static']

FIELDS = ('alpha', 'beta', 'gamma')
INDENT = '    '
SAMPLE_PATH = 'sample.py'


@dataclass(frozen=True, slots=True, kw_only=True)
class Block:
    head: tuple[str, ...]
    tail: tuple[str, ...] = ()


IF_BLOCK = Block(head=('if flag:',))
TRY_BLOCK = Block(head=('try:',), tail=('finally:', f'{INDENT}pass'))
WITH_BLOCK = Block(head=('with context:',))
FOR_BLOCK = Block(head=('for item in items:',))
WHILE_BLOCK = Block(head=('while flag:',))
MATCH_BLOCK = Block(head=('match flag:', f'{INDENT}case _:'))
BLOCKS = (IF_BLOCK, TRY_BLOCK, WITH_BLOCK, FOR_BLOCK, WHILE_BLOCK, MATCH_BLOCK)


def write_indented(lines: Sequence[str], levels: int) -> Sequence[str]:
    return tuple(f'{INDENT * levels}{line}' for line in lines)


def wrap_lines(lines: Sequence[str], block: Block) -> Sequence[str]:
    body = write_indented(lines, len(block.head))
    return tuple(chain(block.head, body, block.tail))


def wrap_all(lines: Sequence[str], blocks: Sequence[Block]) -> Sequence[str]:
    wrapped = tuple(lines)
    for block in reversed(blocks):
        wrapped = tuple(wrap_lines(wrapped, block))

    return wrapped


def write_def(name: str, signature: str, fields: Sequence[str]) -> Sequence[str]:
    reads = tuple(f'{INDENT}value = self.{field}' for field in fields)
    return (f'def {name}({signature}):', f'{INDENT}value = 0', *reads)


def write_signature(first: str, extras: int) -> str:
    return ', '.join((first, *(f'b{index}' for index in range(extras))))


def write_class(lines: Sequence[str]) -> str:
    return '\n'.join(('class Holder:', *write_indented(lines, 1)))


@dataclass(frozen=True, slots=True, kw_only=True)
class Counts:
    parameters: int
    self_fields: int


def measure_by_name(source: str) -> dict[str, Counts]:
    measures = measure_source(source, SAMPLE_PATH)
    return {
        measure.name: Counts(parameters=measure.parameters, self_fields=measure.self_fields)
        for measure in measures
    }


@dataclass(frozen=True, slots=True, kw_only=True)
class BlockedMethod:
    kind: Kind
    blocks: tuple[Block, ...]
    fields: tuple[str, ...]
    extras: int

    @property
    def source(self) -> str:
        first = 'self' if self.kind == 'method' else 'item'
        static = ('@staticmethod',) if self.kind == 'static' else ()
        signature = write_signature(first, self.extras)
        written = write_def('m', signature, self.fields)
        definition = tuple(chain(static, written))
        return write_class(wrap_all(definition, self.blocks))

    @property
    def parameters(self) -> int:
        return self.extras + int(self.kind == 'static')

    @property
    def self_fields(self) -> int:
        return len(self.fields) if self.kind == 'method' else 0


@dataclass(frozen=True, slots=True, kw_only=True)
class ShadowedReceiver:
    outer_fields: tuple[str, ...]
    inner_fields: tuple[str, ...]
    outer_extras: int
    inner_extras: int
    shadows: bool
    blocks: tuple[Block, ...] = ()

    @property
    def source(self) -> str:
        first = 'self' if self.shadows else 'item'
        inner_signature = write_signature(first, self.inner_extras)
        inner = write_def('inner', inner_signature, self.inner_fields)
        outer = write_def('outer', write_signature('self', self.outer_extras), self.outer_fields)
        wrapped = wrap_all(inner, self.blocks)
        indented = write_indented(wrapped, 1)
        nested = tuple(chain(outer, indented))
        return write_class(nested)

    @property
    def inner_self_fields(self) -> int:
        return 0 if self.shadows else len(self.inner_fields)


class TestReceivers:
    blocks = st.lists(st.sampled_from(BLOCKS), min_size=1, max_size=3).map(tuple)
    fields = st.lists(st.sampled_from(FIELDS), unique=True, max_size=3).map(tuple)
    extras = st.integers(0, 2)
    blocked_methods = st.builds(
        BlockedMethod,
        kind=st.sampled_from(('method', 'static')),
        blocks=blocks,
        fields=fields,
        extras=extras,
    )
    shadowed_receivers = st.builds(
        ShadowedReceiver,
        blocks=st.lists(st.sampled_from(BLOCKS), max_size=3).map(tuple),
        outer_fields=fields,
        inner_fields=fields,
        outer_extras=extras,
        inner_extras=extras,
        shadows=st.booleans(),
    )

    @pytest.mark.regression
    @given(spec=blocked_methods)
    @example(
        spec=BlockedMethod(kind='method', blocks=(IF_BLOCK,), fields=('alpha',), extras=1)
    ).via('a def under an if was measured as a function with the receiver as a parameter')
    @example(
        spec=BlockedMethod(
            kind='static', blocks=(TRY_BLOCK, MATCH_BLOCK), fields=('beta',), extras=0
        )
    )
    def test_a_def_under_a_block_is_measured_as_the_oracle_says(self, spec: BlockedMethod) -> None:
        measured = measure_by_name(spec.source)
        assert measured['Holder.m'].parameters == spec.parameters
        assert measured['Holder.m'].self_fields == spec.self_fields

    @given(spec=shadowed_receivers)
    @example(
        spec=ShadowedReceiver(
            outer_fields=('alpha',),
            inner_fields=('beta', 'gamma'),
            outer_extras=0,
            inner_extras=1,
            shadows=True,
        )
    )
    def test_a_shadowed_receiver_counts_none_of_the_outer_reads(
        self, spec: ShadowedReceiver
    ) -> None:
        measured = measure_by_name(spec.source)
        assert measured['Holder.outer.inner'].self_fields == spec.inner_self_fields

    @given(spec=shadowed_receivers)
    def test_the_outer_method_keeps_only_its_own_reads(self, spec: ShadowedReceiver) -> None:
        measured = measure_by_name(spec.source)
        outer = measured['Holder.outer']
        assert outer.parameters == spec.outer_extras
        assert outer.self_fields == len(spec.outer_fields)

    @given(spec=shadowed_receivers)
    def test_a_nested_def_counts_its_receiver_name_as_a_parameter(
        self, spec: ShadowedReceiver
    ) -> None:
        measured = measure_by_name(spec.source)
        assert measured['Holder.outer.inner'].parameters == spec.inner_extras + 1
