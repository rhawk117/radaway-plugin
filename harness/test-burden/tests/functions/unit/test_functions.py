"""Every count of a measured function matches an oracle built with the generated source."""

from dataclasses import dataclass, replace
from itertools import chain
from operator import attrgetter
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal

from hypothesis import example, given
from hypothesis import strategies as st
from radaway_test_burden.functions import measure_source

if TYPE_CHECKING:
    from collections.abc import Sequence

type Kind = Literal['function', 'method', 'static']

FIELDS = ('alpha', 'beta', 'gamma')
FIELD_MARKER = 'FIELD'
INDENT = 4
SAMPLE_PATH = 'sample.py'
ATTRIBUTES = ('first', 'last', 'code_lines', 'cyclomatic', 'parameters', 'self_fields', 'inputs')

LINES = MappingProxyType({
    'plain': ('value = 1',),
    'branch': ('if flag:', '    pass'),
    'chain': ('if flag:', '    pass', 'elif other:', '    pass'),
    'otherwise': ('if flag:', '    pass', 'else:', '    pass'),
    'loop': ('for item in items:', '    pass'),
    'asyncloop': ('async for item in items:', '    pass'),
    'while': ('while flag:', '    pass'),
    'ternary': ('value = 1 if flag else 2',),
    'both': ('value = a and b',),
    'mixed': ('value = a and b or c',),
    'many': ('value = a or b or c and d',),
    'bare': ('value = [x for x in items]',),
    'filtered': ('value = [x for x in items if x]',),
    'twice': ('value = {x for x in items if x if flag}',),
    'handler': ('try:', '    pass', 'except ValueError:', '    pass'),
    'handlers': (
        'try:',
        '    pass',
        'except ValueError:',
        '    pass',
        'except KeyError:',
        '    pass',
    ),
    'cases': ('match flag:', '    case 1:', '        pass', '    case _:', '        pass'),
    'read': ('value = self.FIELD',),
    'augment': ('self.FIELD += 1',),
    'store': ('self.FIELD = 1',),
    'call': ('self.FIELD()',),
    'chained': ('value = self.FIELD.run()',),
    'debug': ("value = f'{self.FIELD=}'",),
    'format': ("value = f'{self.FIELD}'",),
    'lambda': ('value = lambda: self.FIELD if flag else 0',),
    'comment': ('# self.FIELD',),
    'blank': ('',),
})
CYCLOMATIC = MappingProxyType({
    'branch': 1,
    'chain': 2,
    'otherwise': 1,
    'loop': 1,
    'asyncloop': 1,
    'while': 1,
    'ternary': 1,
    'both': 1,
    'mixed': 2,
    'many': 3,
    'filtered': 1,
    'twice': 2,
    'handler': 1,
    'handlers': 2,
    'cases': 2,
    'lambda': 1,
})
READING = frozenset({'read', 'augment', 'chained', 'debug', 'format', 'lambda'})


@dataclass(frozen=True, slots=True, kw_only=True)
class Choice:
    kind: str
    field: str

    @property
    def lines(self) -> Sequence[str]:
        return tuple(line.replace(FIELD_MARKER, self.field) for line in LINES[self.kind])

    @property
    def cyclomatic(self) -> int:
        return CYCLOMATIC.get(self.kind, 0)

    @property
    def reads(self) -> bool:
        return self.kind in READING


@dataclass(frozen=True, slots=True, kw_only=True)
class FuncSpec:
    kind: Kind = 'function'
    name: str = 'outer'
    posonly: int = 0
    positional: int = 0
    kwonly: int = 0
    vararg: bool = False
    kwarg: bool = False
    decorators: int = 0
    pieces: tuple[Choice, ...] = ()
    inner: tuple[FuncSpec, ...] = ()

    @property
    def parameters(self) -> int:
        named = self.posonly + self.positional + self.kwonly
        return named + int(self.vararg) + int(self.kwarg)

    @property
    def signature(self) -> str:
        receiver = ('self',) if self.kind == 'method' else ()
        posonly = tuple(f'a{index}' for index in range(self.posonly))
        slash = ('/',) if posonly else ()
        positional = tuple(f'b{index}' for index in range(self.positional))
        star = ('*args',) if self.vararg else ('*',) if self.kwonly else ()
        kwonly = tuple(f'c{index}' for index in range(self.kwonly))
        kwarg = ('**kwargs',) if self.kwarg else ()
        return ', '.join(chain(receiver, posonly, slash, positional, star, kwonly, kwarg))

    @property
    def body(self) -> Sequence[str]:
        pieces = map(attrgetter('lines'), self.pieces)
        piece_lines = chain.from_iterable(pieces)
        return tuple(chain(('value = 0',), piece_lines))

    @property
    def heading(self) -> Sequence[str]:
        static = ('@staticmethod',) if self.kind == 'static' else ()
        decorators = tuple(f'@decorate{index}' for index in range(self.decorators))
        definition = (f'def {self.name}({self.signature}):',)
        return tuple(chain(static, decorators, definition))


@dataclass(frozen=True, slots=True, kw_only=True)
class Frame:
    indent: int
    start: int
    prefix: str = ''
    receiver: bool = False


@dataclass(frozen=True, slots=True, kw_only=True)
class Expected:
    name: str
    first: int
    last: int
    code_lines: int
    cyclomatic: int
    parameters: int
    self_fields: int

    @property
    def inputs(self) -> int:
        return self.parameters + self.self_fields


@dataclass(frozen=True, slots=True, kw_only=True)
class Layout:
    lines: tuple[str, ...] = ()
    expected: tuple[Expected, ...] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class Sample:
    source: str
    expected: tuple[Expected, ...]


def render_line(line: str, indent: int) -> str:
    return f'{" " * indent}{line}' if line else ''


def check_code(line: str) -> bool:
    return bool(line.strip()) and not line.strip().startswith('#')


def find_last_code(lines: Sequence[str]) -> int:
    return max(index for index, line in enumerate(lines) if check_code(line))


def list_own_lines(spec: FuncSpec, frame: Frame) -> Sequence[str]:
    heading = (render_line(line, frame.indent) for line in spec.heading)
    body = (render_line(line, frame.indent + INDENT) for line in spec.body)
    return tuple(chain(heading, body))


def build_expected(spec: FuncSpec, frame: Frame, lines: Sequence[str]) -> Expected:
    receiver = spec.kind == 'method' or (frame.receiver and spec.kind == 'function')
    weights = map(attrgetter('cyclomatic'), spec.pieces)
    fields = {choice.field for choice in spec.pieces if choice.reads and receiver}
    last_code = find_last_code(lines)
    code_lines = sum(map(check_code, lines))
    return Expected(
        name=f'{frame.prefix}{spec.name}',
        first=frame.start,
        last=frame.start + last_code,
        code_lines=code_lines,
        cyclomatic=1 + sum(weights),
        parameters=spec.parameters,
        self_fields=len(fields),
    )


def build_layout(spec: FuncSpec, frame: Frame) -> Layout:
    receiver = spec.kind == 'method' or (frame.receiver and spec.kind == 'function')
    own_lines = list_own_lines(spec, frame)
    own = build_expected(spec, frame, own_lines)
    lines = list(own_lines)
    nested: list[Expected] = []
    for index, child in enumerate(spec.inner):
        inner_frame = Frame(
            indent=frame.indent + INDENT,
            start=frame.start + len(lines),
            prefix=f'{own.name}.',
            receiver=receiver,
        )
        placed = build_layout(replace(child, name=f'inner{index}'), inner_frame)
        lines.extend(placed.lines)
        nested.extend(placed.expected)

    whole = replace(own, last=frame.start + find_last_code(lines))
    return Layout(lines=tuple(lines), expected=(whole, *nested))


def write_sample(spec: FuncSpec) -> Sample:
    if spec.kind == 'function':
        layout = build_layout(spec, Frame(indent=0, start=1))
        return Sample(source='\n'.join(layout.lines), expected=layout.expected)

    frame = Frame(indent=INDENT, start=2, prefix='Holder.')
    layout = build_layout(spec, frame)
    source = '\n'.join(('class Holder:', *layout.lines))
    return Sample(source=source, expected=layout.expected)


def find_mismatches(expected: Expected, measured: object) -> set[str]:
    return {
        f'{expected.name}.{attribute}'
        for attribute in ATTRIBUTES
        if getattr(measured, attribute, None) != getattr(expected, attribute)
    }


def find_wrong(spec: FuncSpec) -> set[str]:
    sample = write_sample(spec)
    measures = measure_source(sample.source, SAMPLE_PATH)
    measured = {measure.name: measure for measure in measures}
    wrong = set(measured) ^ {item.name for item in sample.expected}
    for item in sample.expected:
        wrong |= find_mismatches(item, measured.get(item.name))

    return wrong


ALPHA_READ = Choice(kind='read', field='alpha')
BETA_READ = Choice(kind='read', field='beta')
BRANCH = Choice(kind='branch', field='beta')
LOOP = Choice(kind='loop', field='alpha')
CALLED = Choice(kind='call', field='alpha')
CHAINED = Choice(kind='chained', field='beta')
DEBUG = Choice(kind='debug', field='alpha')
SIBLING = FuncSpec(pieces=(LOOP,))
DEEPER = FuncSpec(pieces=(BRANCH, BETA_READ), decorators=1)
NESTED = FuncSpec(kind='method', positional=1, pieces=(ALPHA_READ,), inner=(DEEPER, SIBLING))
VARIADIC = FuncSpec(posonly=1, positional=1, kwonly=1, vararg=True, kwarg=True)
SELF_CALL = FuncSpec(kind='method', vararg=True, kwarg=True, pieces=(CALLED, CHAINED))
DEBUG_FORM = FuncSpec(kind='method', pieces=(DEBUG, ALPHA_READ))
STATIC = FuncSpec(kind='static', positional=1, pieces=(ALPHA_READ,))


class TestMeasureSource:
    choices = st.builds(Choice, kind=st.sampled_from(tuple(LINES)), field=st.sampled_from(FIELDS))
    piece_lists = st.lists(choices, max_size=6).map(tuple)
    counts = st.integers(0, 2)
    leaves = st.builds(
        FuncSpec,
        kind=st.just('function'),
        posonly=counts,
        positional=counts,
        kwonly=counts,
        vararg=st.booleans(),
        kwarg=st.booleans(),
        decorators=counts,
        pieces=piece_lists,
    )
    specs = st.builds(
        FuncSpec,
        kind=st.sampled_from(('function', 'method', 'static')),
        posonly=counts,
        positional=counts,
        kwonly=counts,
        vararg=st.booleans(),
        kwarg=st.booleans(),
        decorators=counts,
        pieces=piece_lists,
        inner=st.lists(leaves, max_size=2).map(tuple),
    )
    stub_bodies = ('pass', '...', '"""Note."""', '"""Note."""\n    pass', 'pass\n    ...')
    overloads = ('@overload', '@typing.overload', '@t.overload')

    def list_names(self, source: str) -> set[str]:
        return {measure.name for measure in measure_source(source, SAMPLE_PATH)}

    @given(spec=specs)
    @example(spec=NESTED)
    @example(spec=VARIADIC)
    @example(spec=SELF_CALL)
    @example(spec=DEBUG_FORM)
    @example(spec=STATIC)
    def test_every_count_matches_the_oracle(self, spec: FuncSpec) -> None:
        assert not find_wrong(spec)

    @given(spec=specs)
    def test_every_measure_carries_the_path(self, spec: FuncSpec) -> None:
        measures = measure_source(write_sample(spec).source, SAMPLE_PATH)
        paths = {measure.path for measure in measures}
        assert paths == {SAMPLE_PATH}

    @given(body=st.sampled_from(stub_bodies))
    @example(body='...')
    def test_a_stub_is_left_out(self, body: str) -> None:
        source = f'def stub():\n    {body}\n\n\ndef kept():\n    return 1\n'
        assert self.list_names(source) == {'kept'}

    @given(decorator=st.sampled_from(overloads), body=st.sampled_from((*stub_bodies, 'return 1')))
    @example(decorator='@overload', body='...')
    def test_an_overload_is_left_out(self, decorator: str, body: str) -> None:
        source = f'{decorator}\ndef stub():\n    {body}\n\n\ndef kept():\n    return 1\n'
        assert self.list_names(source) == {'kept'}

    def test_an_async_function_is_measured(self) -> None:
        source = 'async def fetch(url):\n    return await url\n'
        assert self.list_names(source) == {'fetch'}
