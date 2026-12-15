"""Generated functions, fix credits and sources the test-burden tests share."""

from dataclasses import dataclass
from itertools import chain, starmap
from textwrap import indent
from types import MappingProxyType
from typing import TYPE_CHECKING

from hypothesis import strategies as st
from radaway_test_burden.credits import FixCredit
from radaway_test_burden.functions import FunctionMeasure, measure_source

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from hypothesis.strategies import SearchStrategy

LEVEL = '    '
SAMPLE_PATH = 'sample.py'
TARGET = 'target'
PLAIN = 'value = 1'
FULL_SHARE = 1.0
CREDIT_HOW = 'blame'


@dataclass(frozen=True, slots=True, kw_only=True)
class Row:
    lines: int
    branches: int
    fixed: bool
    parameters: int = 0
    self_fields: int = 0
    burden_bits: float = 0.0
    seams: int = 0

    @property
    def inputs(self) -> int:
        return self.parameters + self.self_fields


type File = Sequence[Row]


@dataclass(frozen=True, slots=True, kw_only=True)
class Shape:
    lines: SearchStrategy[int]
    branches: SearchStrategy[int]
    fields: SearchStrategy[int]


def build_rows(
    inputs: SearchStrategy[int], shape: Shape, *, fixed: bool
) -> SearchStrategy[Sequence[Row]]:
    row = st.builds(
        Row,
        parameters=inputs,
        self_fields=shape.fields,
        lines=shape.lines,
        branches=shape.branches,
        fixed=st.just(fixed),
    )
    return st.lists(row, min_size=1, max_size=4)


def join_halves(halves: tuple[Sequence[Row], Sequence[Row]]) -> File:
    return tuple(chain(*halves))


def build_halved_file(
    fixed: SearchStrategy[Sequence[Row]], unfixed: SearchStrategy[Sequence[Row]]
) -> SearchStrategy[File]:
    return st.tuples(fixed, unfixed).map(join_halves)


def build_shaped_file(
    fixed_inputs: SearchStrategy[int], unfixed_inputs: SearchStrategy[int], shape: Shape
) -> SearchStrategy[File]:
    fixed = build_rows(fixed_inputs, shape, fixed=True)
    unfixed = build_rows(unfixed_inputs, shape, fixed=False)
    return build_halved_file(fixed, unfixed)


def build_package(
    file: SearchStrategy[File], size: int, high: int
) -> SearchStrategy[Sequence[File]]:
    return st.lists(file, min_size=size, max_size=high)


def measure_row(path: str, position: int, row: Row) -> FunctionMeasure:
    return FunctionMeasure(
        path=path,
        name=f'fn{position}',
        first=position,
        last=position,
        code_lines=row.lines,
        cyclomatic=row.branches,
        parameters=row.parameters,
        self_fields=row.self_fields,
        burden_bits=row.burden_bits,
        seams=row.seams,
    )


def measure_file(index: int, file: File) -> Sequence[FunctionMeasure]:
    path = f'mod{index}.py'
    return tuple(measure_row(path, position, row) for position, row in enumerate(file))


def measure_package(files: Sequence[File]) -> Sequence[FunctionMeasure]:
    per_file = starmap(measure_file, enumerate(files))
    return tuple(chain.from_iterable(per_file))


def build_credit(path: str, position: int, share: float = FULL_SHARE) -> FixCredit:
    return FixCredit(
        commit=f'c{path}-{position}',
        path=path,
        name=f'fn{position}',
        how=CREDIT_HOW,
        share=share,
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class FixedSpot:
    path: str
    position: int


def list_fixed_spots(index: int, file: File) -> Sequence[FixedSpot]:
    path = f'mod{index}.py'
    return tuple(
        FixedSpot(path=path, position=position) for position, row in enumerate(file) if row.fixed
    )


def list_credits(files: Sequence[File], share: float = FULL_SHARE) -> Sequence[FixCredit]:
    per_file = starmap(list_fixed_spots, enumerate(files))
    fixed = chain.from_iterable(per_file)
    return tuple(build_credit(spot.path, spot.position, share) for spot in fixed)


SHAPES = MappingProxyType({
    'function': ('', ()),
    'method': ('', ('self',)),
    'static': ('@staticmethod\n', ()),
    'classmethod': ('@classmethod\n', ('cls',)),
})


def measure_target(source: str) -> FunctionMeasure:
    measures = measure_source(source, SAMPLE_PATH)
    return next(measure for measure in measures if measure.name.endswith(TARGET))


def build_target(body: str, signature: str = '', prelude: str = '') -> str:
    return f'{prelude}def target({signature}):\n{indent(body, LEVEL)}\n'


def measure_body(snippets: Sequence[str]) -> FunctionMeasure:
    body = '\n'.join((PLAIN, *snippets))
    return measure_target(build_target(body))


def build_definition(kind: str, parameters: Sequence[str], body: str = 'return 1') -> str:
    decorator, receivers = SHAPES[kind]
    signature = ', '.join(chain(receivers, parameters))
    definition = build_target(body, signature)
    if kind == 'function':
        return definition

    decorated = f'{decorator}{definition}'
    return f'class Box:\n{indent(decorated, LEVEL)}'


def render_parameter(index: int, annotation: str) -> str:
    return f'p{index}: {annotation}'.removesuffix(': ')


def build_parameters(annotations: Sequence[str]) -> Sequence[str]:
    numbered = enumerate(annotations)
    return tuple(starmap(render_parameter, numbered))


def find_bit_misses(snippets: Iterable[str], expected: float) -> set[str]:
    bits = {snippet: measure_body((snippet,)).burden_bits for snippet in snippets}
    return {snippet for snippet, found in bits.items() if found != expected}
