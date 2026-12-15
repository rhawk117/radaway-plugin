"""The burden bits and seams of a measured function match an oracle built with the source."""

import math
from collections import ChainMap
from itertools import batched, chain, repeat
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from hypothesis import given
from hypothesis import strategies as st
from radaway_testkit.burden import (
    PLAIN,
    SHAPES,
    build_definition,
    build_parameters,
    build_target,
    find_bit_misses,
    measure_body,
    measure_target,
)

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from radaway_test_burden.functions import FunctionMeasure


WIDE = 3


def split_words(text: str) -> Sequence[str]:
    return text.split()


def split_texts(texts: str) -> Sequence[str]:
    return texts.split(',')


def index_groups[Key](groups: Mapping[Key, Sequence[str]]) -> Mapping[str, Key]:
    layers = (dict.fromkeys(words, key) for key, words in groups.items())
    merged = dict(ChainMap(*layers))
    return MappingProxyType(merged)


PATH_SHAPES = MappingProxyType({
    'if flag:\n    pass': 2,
    'if a:\n    pass\nelif b:\n    pass': 3,
    'if a and b:\n    pass': 3,
    'for item in items:\n    pass': 2,
    'while flag:\n    pass': 2,
    'for item in items:\n    if flag:\n        pass': 3,
    'for item in items:\n    pass\nelse:\n    pass': 2,
    'try:\n    pass\nexcept ValueError:\n    pass': 2,
    'try:\n    pass\nexcept ValueError:\n    pass\nexcept KeyError:\n    pass': 3,
    'try:\n    pass\nexcept A:\n    pass\nfinally:\n    if flag:\n        pass': 4,
    'match flag:\n    case 1:\n        pass\n    case _:\n        pass': 2,
    'match flag:\n    case 1:\n        pass\n    case 2:\n        pass': 3,
    'match flag:\n    case 1:\n        pass\n    case _ if other:\n        pass': 3,
    'with ctx:\n    if flag:\n        pass': 2,
    'value = 1 if flag else 2': 2,
    'value = (1 if a else 2) + (3 if b else 4)': 3,
    'if (1 if a else 2):\n    pass': 3,
    'value = lambda: 1 if flag else 2': 2,
    'def inner():\n    if flag:\n        pass': 1,
    'class Inner:\n    if flag:\n        pass': 1,
})

ANNOTATION_GROUPS = MappingProxyType({
    1: split_words('Literal["a"]'),
    2: (
        *split_words('bool str bytes Widget Color Any Callable[[int],int] int|str int|str|None'),
        '',
    ),
    3: split_words(
        'Literal["a","b","c"] None|bool bool|None Optional[bool] typing.Optional[str] '
        'list[int] tuple[int,...] set[int] frozenset[int] dict[str,int] Sequence[int] '
        'Mapping[str,int] Iterable[int] Collection[int] Iterator[int] List[int] '
        'collections.abc.Sequence[int] int float complex Decimal Fraction'
    ),
    4: split_words('int|None Optional[list[int]]'),
})
ANNOTATIONS = index_groups(ANNOTATION_GROUPS)

HIDDEN = MappingProxyType({
    'clock': split_words(
        'time.time() time.time_ns() time.monotonic() time.perf_counter() time.localtime() '
        'time.gmtime() datetime.datetime.now() datetime.now() dt.datetime.now() '
        'datetime.today() datetime.utcnow() date.today()'
    ),
    'randomness': split_words(
        'random.random() random.choice(items) secrets.token_hex() uuid.uuid1() uuid.uuid4() '
        'os.urandom(8)'
    ),
    'environment': split_words(
        'os.environ os.environ["HOME"] os.environ.get("HOME") os.getenv("HOME") '
        'os.putenv("A","B") sys.argv'
    ),
    'filesystem': split_words(
        'open(name) io.open(name) os.listdir(name) os.scandir(name) os.walk(name) '
        'os.stat(name) os.remove(name) os.unlink(name) os.rename(name,other) '
        'os.makedirs(name) os.mkdir(name) os.path.exists(name) os.path.isfile(name) '
        'os.path.isdir(name) os.path.getsize(name) shutil.copy(name,other) '
        'shutil.rmtree(name) path.read_text() Path(name).read_bytes() path.write_text(text) '
        'path.write_bytes(data) path.iterdir() path.mkdir() path.unlink() path.glob("*") '
        'path.rglob("*")'
    ),
    'network': split_words(
        'socket.socket() socket.create_connection(address) urllib.request.urlopen(url) '
        'http.client.HTTPSConnection(host) smtplib.SMTP(host) ftplib.FTP(host)'
    ),
})
KIND_OF = index_groups(HIDDEN)
NEUTRAL = split_words(
    'helper() time.sleep(1) os.path.join(a,b) json.loads(text) value=len(items) '
    'datetime.timedelta(days=1) path.exists() os.environment sys.path logger.info(message) '
    'URL() mod.helper()'
)

SEAMS_WORDS = split_words(
    'Foo() Foo mod.Foo() mod.Foo HTTPServer() HTTPServer time.time() time.time '
    'datetime.datetime.now() datetime.datetime.now random.random() random.random '
    'subprocess.run(cmd) subprocess.run subprocess.Popen(cmd) subprocess.Popen '
    'print(value) print input() input open(name) open path.read_text() path.read_text '
    'Path(name).read_text() Path,.read_text os.getenv("A") os.getenv '
    'socket.socket() socket.socket'
)
SEAMS_PAIRS = batched(SEAMS_WORDS, 2, strict=True)
SEAMS = MappingProxyType(dict(SEAMS_PAIRS))


class TestPaths:
    sequences = st.lists(st.sampled_from(tuple(PATH_SHAPES)), max_size=4)

    def test_every_shape_has_its_npath(self) -> None:
        failures = {
            snippet
            for snippet, paths in PATH_SHAPES.items()
            if measure_body((snippet,)).burden_bits != pytest.approx(math.log2(paths))
        }
        assert not failures

    @given(snippets=sequences)
    def test_statements_multiply(self, snippets: Sequence[str]) -> None:
        paths = math.prod(PATH_SHAPES[snippet] for snippet in snippets)
        assert measure_body(snippets).burden_bits == pytest.approx(math.log2(paths))


class TestDomain:
    kinds = st.sampled_from(tuple(SHAPES))
    annotations = st.lists(st.sampled_from(tuple(ANNOTATIONS)), max_size=4)

    def measure_domain(self, kind: str, parameters: Sequence[str]) -> FunctionMeasure:
        return measure_target(build_definition(kind, parameters))

    def measure_annotation(self, annotation: str) -> FunctionMeasure:
        return self.measure_domain('function', build_parameters((annotation,)))

    def test_every_annotation_has_its_partitions(self) -> None:
        failures = {
            annotation
            for annotation, partitions in ANNOTATIONS.items()
            if self.measure_annotation(annotation).burden_bits
            != pytest.approx(math.log2(partitions))
        }
        assert not failures

    @given(
        kind=kinds,
        annotations=annotations,
        vararg=st.booleans(),
        kwarg=st.booleans(),
    )
    def test_parameters_multiply(
        self, kind: str, annotations: Sequence[str], *, vararg: bool, kwarg: bool
    ) -> None:
        stars = chain(repeat('*args', vararg), repeat('**kwargs', kwarg))
        variadic = tuple(stars)
        built = build_parameters(annotations)
        parameters = tuple(chain(built, variadic))
        partitions = math.prod(ANNOTATIONS[text] for text in annotations)
        measure = self.measure_domain(kind, parameters)
        domain = partitions * WIDE ** len(variadic)
        assert measure.burden_bits == pytest.approx(math.log2(domain))

    def test_every_parameter_form_counts(self) -> None:
        source = build_target('return 1', 'a: bool, /, b: bool, *, c: bool')
        assert measure_target(source).burden_bits == pytest.approx(3.0)


class TestHidden:
    cases = st.lists(st.sampled_from(tuple(KIND_OF)), max_size=4)

    def test_every_snippet_touches_its_kind(self) -> None:
        assert not find_bit_misses(KIND_OF, 1.0)

    @given(snippets=cases)
    def test_each_distinct_kind_adds_one_bit(self, snippets: Sequence[str]) -> None:
        kinds = {KIND_OF[snippet] for snippet in snippets}
        assert measure_body(snippets).burden_bits == len(kinds)

    def test_unrelated_calls_hide_nothing(self) -> None:
        assert not find_bit_misses(NEUTRAL, 0.0)

    @given(fields=st.sets(st.sampled_from(('alpha', 'beta', 'gamma'))))
    def test_reading_self_fields_adds_one_bit(self, fields: set[str]) -> None:
        reads = '\n'.join(f'value = self.{field}' for field in fields)
        measure = measure_target(build_definition('method', (), reads or PLAIN))
        assert measure.burden_bits == float(bool(fields))


class TestGlobals:
    names = st.from_regex(r'v_[a-z]{1,6}', fullmatch=True)

    def weigh(self, name: str, body: str, signature: str = '', *, defined: bool = True) -> float:
        prelude = f'{name} = 0\n\n' if defined else ''
        return measure_target(build_target(body, signature, prelude)).burden_bits

    @given(name=names)
    def test_reading_a_module_name_adds_one_bit(self, name: str) -> None:
        assert self.weigh(name, f'return {name}') == 1.0

    @given(name=names)
    def test_a_constant_adds_nothing(self, name: str) -> None:
        assert self.weigh(name.upper(), f'return {name.upper()}') == 0.0

    @given(name=names)
    def test_declaring_a_global_adds_one_bit(self, name: str) -> None:
        assert self.weigh(name, f'global {name}\n{name} = 1', defined=False) == 1.0

    @given(name=names)
    def test_a_parameter_of_that_name_adds_only_its_domain(self, name: str) -> None:
        assert self.weigh(name, f'return {name}', name) == 1.0

    @given(name=names)
    def test_a_local_of_that_name_adds_nothing(self, name: str) -> None:
        assert self.weigh(name, f'{name} = 1\nreturn {name}') == 0.0

    @given(name=names)
    def test_a_name_missing_from_the_module_adds_nothing(self, name: str) -> None:
        assert self.weigh(name, f'return {name}', defined=False) == 0.0

    @given(name=names)
    def test_a_nested_function_owns_its_reads(self, name: str) -> None:
        assert self.weigh(name, f'def inner():\n    return {name}\nreturn inner') == 0.0


class TestSeams:
    cases = st.lists(st.sampled_from(tuple(SEAMS)), max_size=5)

    def test_every_snippet_has_its_seams(self) -> None:
        failures = {
            snippet
            for snippet, texts in SEAMS.items()
            if measure_body((snippet,)).seams != len(split_texts(texts))
        }
        assert not failures

    @given(snippets=cases)
    def test_seams_count_distinct_callees(self, snippets: Sequence[str]) -> None:
        texts = (SEAMS[snippet] for snippet in snippets)
        callees = chain.from_iterable(map(split_texts, texts))
        assert measure_body(snippets).seams == len(set(callees))


class TestBurden:
    def test_a_function_with_nothing_to_test_scores_zero(self) -> None:
        measure = measure_target(build_target('return 1'))
        assert measure.burden_bits == 0.0
        assert measure.seams == 0

    def test_the_bits_of_all_three_parts_add_up(self) -> None:
        body = 'started = time.time()\nif flag:\n    return started'
        measure = measure_target(build_target(body, 'flag: bool'))
        assert measure.burden_bits == pytest.approx(3.0)
