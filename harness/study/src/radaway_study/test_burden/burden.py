"""Burden of one function in bits (NPATH, input domain, hidden kinds) and its seams."""

import ast
import math
import re
from dataclasses import dataclass
from itertools import chain, islice, repeat
from types import MappingProxyType, NoneType
from typing import TYPE_CHECKING, Literal

from radaway_study.test_burden.counts import DEFINITIONS

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from radaway_study.test_burden.counts import FunctionNode

type Kind = Literal[
    'clock', 'randomness', 'environment', 'filesystem', 'network', 'globals', 'self'
]
type Segments = tuple[str, ...]

STRUCTURES = (ast.stmt, ast.excepthandler, ast.match_case)
CAP_WORDS = re.compile(r'[A-Z]\w*[a-z]\w*')
NARROW = 2
WIDE = 3


def split_words(text: str) -> Sequence[str]:
    return text.split()


CALL_PATTERNS: Mapping[Kind, Sequence[str]] = MappingProxyType({
    'clock': split_words(
        'time.time time.time_ns time.monotonic time.perf_counter time.localtime time.gmtime '
        'datetime.now datetime.today datetime.utcnow date.today'
    ),
    'randomness': split_words('random.* secrets.* uuid.uuid1 uuid.uuid4 os.urandom'),
    'environment': split_words('os.getenv os.putenv'),
    'filesystem': split_words(
        'open io.open os.listdir os.scandir os.walk os.stat os.remove os.unlink os.rename '
        'os.makedirs os.mkdir os.path.exists os.path.isfile os.path.isdir os.path.getsize shutil.*'
    ),
    'network': split_words('socket.* urllib.request.* http.client.* smtplib.* ftplib.*'),
})
ENVIRONMENT_READS = split_words('os.environ sys.argv')
EXTRA_SEAMS = split_words('subprocess.* print input')
FILE_METHODS = frozenset(
    split_words('read_text read_bytes write_text write_bytes iterdir mkdir unlink glob rglob')
)
WIDE_NAMES = frozenset(
    split_words(
        'list tuple set frozenset dict sequence mapping iterable collection iterator '
        'int float complex decimal fraction'
    )
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Subject:
    function: FunctionNode
    owned: Sequence[ast.AST] = ()
    skipped: int
    self_fields: int
    names: frozenset[str] = frozenset()


def split_dotted(node: ast.AST) -> Segments:
    if isinstance(node, ast.Name):
        return (node.id,)

    if isinstance(node, ast.Attribute):
        return (*split_dotted(node.value), node.attr)

    return ('',)


def find_last_name(node: ast.AST) -> str:
    segments = split_dotted(node)
    return segments[-1]


def check_pattern(segments: Segments, pattern: str) -> bool:
    parts = tuple(pattern.split('.'))
    if len(parts) == 1:
        return segments == parts

    width = len(parts)
    if parts[-1] == '*':
        module = segments[-width:-1]
        return module == parts[:-1]

    tail = segments[-width:]
    return tail == parts


def check_any(segments: Segments, patterns: Iterable[str]) -> bool:
    return any(check_pattern(segments, pattern) for pattern in patterns)


def pick_call_kinds(segments: Segments) -> set[Kind]:
    named = {kind for kind, patterns in CALL_PATTERNS.items() if check_any(segments, patterns)}
    last = segments[-1]
    is_method = len(segments) > 1 and last in FILE_METHODS
    methods: set[Kind] = {'filesystem'} if is_method else set()
    return named.union(methods)


def list_targets(owned: Sequence[ast.AST]) -> Sequence[Segments]:
    calls = (node for node in owned if isinstance(node, ast.Call))
    return tuple(split_dotted(call.func) for call in calls)


def pick_read_kinds(owned: Sequence[ast.AST]) -> set[Kind]:
    loads = (
        node for node in owned if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load)
    )
    reads = map(split_dotted, loads)
    touched = any(check_any(segments, ENVIRONMENT_READS) for segments in reads)
    return {'environment'} if touched else set()


def find_module_names(body: Sequence[ast.stmt]) -> frozenset[str]:
    statements = (node for node in body if isinstance(node, (ast.Assign, ast.AnnAssign)))
    nodes = chain.from_iterable(map(ast.walk, statements))
    stored = {
        node.id for node in nodes if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)
    }
    return frozenset(name for name in stored if not name.isupper())


def list_names(owned: Sequence[ast.AST], context: type[ast.expr_context]) -> set[str]:
    names = (node for node in owned if isinstance(node, ast.Name))
    return {node.id for node in names if isinstance(node.ctx, context)}


def check_global_touch(subject: Subject) -> bool:
    if any(isinstance(node, ast.Global) for node in subject.owned):
        return True

    shadowed = list_names(subject.owned, ast.Store)
    shadowed.update(
        node.arg for node in ast.walk(subject.function.args) if isinstance(node, ast.arg)
    )
    reads = list_names(subject.owned, ast.Load)
    return bool(reads.intersection(subject.names).difference(shadowed))


def find_kinds(subject: Subject) -> set[Kind]:
    targets = list_targets(subject.owned)
    called = chain.from_iterable(map(pick_call_kinds, targets))
    globals_kind: set[Kind] = {'globals'} if check_global_touch(subject) else set()
    fields: set[Kind] = {'self'} if subject.self_fields else set()
    return set(called).union(pick_read_kinds(subject.owned), globals_kind, fields)


def check_seam(segments: Segments) -> bool:
    if CAP_WORDS.fullmatch(segments[-1]):
        return True

    return bool(pick_call_kinds(segments)) or check_any(segments, EXTRA_SEAMS)


def count_seams(owned: Sequence[ast.AST]) -> int:
    seams = filter(check_seam, list_targets(owned))
    texts = map('.'.join, seams)
    return len(set(texts))


def walk_expressions(statement: ast.AST) -> Iterator[ast.AST]:
    pending = [
        child for child in ast.iter_child_nodes(statement) if not isinstance(child, STRUCTURES)
    ]
    while pending:
        node = pending.pop()
        yield node
        pending.extend(ast.iter_child_nodes(node))


def count_conditionals(statement: ast.AST) -> int:
    return sum(isinstance(node, ast.IfExp) for node in walk_expressions(statement))


def count_operators(test: ast.expr) -> int:
    operations = tuple(node.values for node in ast.walk(test) if isinstance(node, ast.BoolOp))
    return sum(map(len, operations)) - len(operations)


def count_try(node: ast.Try | ast.TryStar) -> int:
    body = count_block(chain(node.body, node.orelse))
    handlers = sum(count_block(handler.body) for handler in node.handlers)
    return (body + handlers) * count_block(node.finalbody)


def check_wildcard(case: ast.match_case) -> bool:
    pattern = case.pattern
    return isinstance(pattern, ast.MatchAs) and pattern.pattern is None and case.guard is None


def count_match(cases: Sequence[ast.match_case]) -> int:
    total = sum(count_block(case.body) for case in cases)
    return total + (0 if any(map(check_wildcard, cases)) else 1)


def count_compound(statement: ast.stmt) -> int:
    if isinstance(statement, ast.If):
        branches = count_block(statement.body) + count_block(statement.orelse)
        return branches + count_operators(statement.test)

    if isinstance(statement, (ast.For, ast.AsyncFor, ast.While)):
        return count_block(statement.body) + count_block(statement.orelse)

    if isinstance(statement, (ast.Try, ast.TryStar)):
        return count_try(statement)

    if isinstance(statement, ast.Match):
        return count_match(statement.cases)

    if isinstance(statement, (ast.With, ast.AsyncWith)):
        return count_block(statement.body)

    return 1


def count_statement(statement: ast.stmt) -> int:
    if isinstance(statement, (*DEFINITIONS, ast.ClassDef)):
        return 1

    return count_compound(statement) + count_conditionals(statement)


def count_block(statements: Iterable[ast.stmt]) -> int:
    return math.prod(map(count_statement, statements))


def check_none(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, NoneType)


def flatten_union(node: ast.expr) -> Sequence[ast.expr]:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        left = flatten_union(node.left)
        right = flatten_union(node.right)
        return tuple(chain(left, right))

    return (node,)


def count_union(annotation: ast.BinOp) -> int:
    members = flatten_union(annotation)
    others = tuple(member for member in members if not check_none(member))
    pair = len(members) == NARROW
    if pair and len(others) == 1:
        return count_partitions(others[0]) + 1

    return NARROW


def count_named(name: str) -> int:
    return WIDE if name.lower() in WIDE_NAMES else NARROW


def count_subscript(annotation: ast.Subscript) -> int:
    name = find_last_name(annotation.value)
    if name == 'Literal':
        values = annotation.slice
        return len(values.elts) if isinstance(values, ast.Tuple) else 1

    if name == 'Optional':
        return count_partitions(annotation.slice) + 1

    return count_named(name)


def count_partitions(annotation: ast.expr | None) -> int:
    if annotation is None:
        return NARROW

    if isinstance(annotation, ast.BinOp):
        return count_union(annotation)

    if isinstance(annotation, ast.Subscript):
        return count_subscript(annotation)

    return count_named(find_last_name(annotation))


def count_domain(arguments: ast.arguments, skipped: int) -> int:
    receivers = chain(arguments.posonlyargs, arguments.args)
    named = chain(islice(receivers, skipped, None), arguments.kwonlyargs)
    variadic = sum(item is not None for item in (arguments.vararg, arguments.kwarg))
    partitions = (count_partitions(argument.annotation) for argument in named)
    padding = repeat(WIDE, variadic)
    return math.prod(chain(partitions, padding))


def weigh_bits(subject: Subject) -> float:
    paths = math.log2(count_block(subject.function.body))
    domain = math.log2(count_domain(subject.function.args, subject.skipped))
    return paths + domain + len(find_kinds(subject))
