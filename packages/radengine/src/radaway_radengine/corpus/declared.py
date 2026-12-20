"""What a value is declared to be, and whether a declared type can be falsy without being None."""

import ast
import itertools
import operator
from collections import ChainMap, Counter
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, TypeIs

from radaway_core.graphs import AdjacencyEdges, walk_reachable
from radaway_core.grouping import group_by

from radaway_radengine.corpus.scope import read_tail_name, walk_statements

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Mapping, Sequence

    from radaway_radengine.corpus.domain import ClassInfo, Corpus, FunctionInfo

OPTIONAL_TYPE = 'Optional'
LITERAL_TYPE = 'Literal'
RECEIVER = 'self'
SINGLE_BINDING = 1
HEAD = 0
TAIL = slice(1, None)
NAME_KEY = operator.attrgetter('name')
NODE_NAME_KEY = operator.attrgetter('node.name')
LINE_KEY = operator.attrgetter('line')
PROPERTY_DECORATORS = frozenset(('property', 'cached_property'))
TRUTH_METHODS = frozenset(('__bool__', '__len__'))
TRUTHY_TYPES = frozenset((
    'ABC',
    'BaseException',
    'BaseModel',
    'Enum',
    'Exception',
    'Generic',
    'Match',
    'Path',
    'Pattern',
    'PosixPath',
    'PurePath',
    'PurePosixPath',
    'PureWindowsPath',
    'Struct',
    'WindowsPath',
    'date',
    'datetime',
    'object',
))


@dataclass(frozen=True, slots=True, kw_only=True)
class DeclaredType:
    members: frozenset[str] = frozenset()


UNDECLARED = DeclaredType()


def check_none(node: ast.expr) -> bool:
    return isinstance(node, ast.Constant) and node.value is None


def read_quoted(annotation: ast.expr) -> ast.expr:
    quoted = annotation.value if isinstance(annotation, ast.Constant) else None
    if not isinstance(quoted, str):
        return annotation

    try:
        return ast.parse(quoted, mode='eval').body
    except SyntaxError:
        return annotation


def list_union_members(annotation: ast.expr) -> Sequence[ast.expr]:
    written = read_quoted(annotation)
    if isinstance(written, ast.BinOp):
        sides = map(list_union_members, (written.left, written.right))
        return tuple(itertools.chain.from_iterable(sides))

    if isinstance(written, ast.Subscript) and read_tail_name(written) == OPTIONAL_TYPE:
        return list_union_members(written.slice)

    return () if check_none(written) else (written,)


def read_declared_type(annotation: ast.expr | None) -> DeclaredType:
    if not annotation:
        return UNDECLARED

    members = map(read_tail_name, list_union_members(annotation))
    return DeclaredType(members=frozenset(members))


def read_signature_types(function: FunctionInfo) -> dict[str, DeclaredType]:
    arguments = function.node.args
    named = itertools.chain(arguments.posonlyargs, arguments.args, arguments.kwonlyargs)
    declared = {arg.arg: read_declared_type(arg.annotation) for arg in named}
    if function.owner:
        declared[RECEIVER] = DeclaredType(members=frozenset((function.owner.name,)))
    return declared


def check_property(decorators: Sequence[ast.expr]) -> bool:
    names = map(read_tail_name, decorators)
    return not PROPERTY_DECORATORS.isdisjoint(names)


def map_member_annotations(info: ClassInfo) -> dict[str, ast.expr | None]:
    methods = info.method_nodes
    computed = {node.name: node.returns for node in methods if check_property(node.decorator_list)}
    annotated = (node for node in info.node.body if isinstance(node, ast.AnnAssign))
    fields = {read_tail_name(node.target): node.annotation for node in annotated}
    return {**computed, **fields}


def check_literal(annotation: ast.expr, aliases: frozenset[str]) -> bool:
    written = read_quoted(annotation)
    if isinstance(written, ast.Name):
        return written.id in aliases

    return isinstance(written, ast.Subscript) and read_tail_name(written) == LITERAL_TYPE


def check_literal_alias(node: ast.stmt) -> TypeIs[ast.TypeAlias]:
    return isinstance(node, ast.TypeAlias) and check_literal(node.value, frozenset())


def read_literal_aliases(body: Sequence[ast.stmt]) -> frozenset[str]:
    aliases = filter(check_literal_alias, body)
    return frozenset(alias.name.id for alias in aliases)


def list_literal_fields(info: ClassInfo) -> frozenset[str]:
    aliases = read_literal_aliases(info.source.tree.body)
    annotations = map_member_annotations(info)
    literal = (
        name
        for name, annotation in annotations.items()
        if annotation is not None and check_literal(annotation, aliases)
    )
    return frozenset(literal)


@dataclass(frozen=True, slots=True, kw_only=True)
class ClassLineage:
    classes: Mapping[str, Sequence[ClassInfo]] = field(default_factory=dict)
    bases: Mapping[str, set[str]] = field(default_factory=dict)
    subclasses: Mapping[str, set[str]] = field(default_factory=dict)

    def list_lineage(self, name: str) -> set[str]:
        family = walk_reachable((name,), AdjacencyEdges(adjacency=self.subclasses))
        return walk_reachable(family, AdjacencyEdges(adjacency=self.bases))

    def list_classes(self, names: Iterable[str]) -> Sequence[ClassInfo]:
        found = (self.classes.get(name, ()) for name in names)
        return tuple(itertools.chain.from_iterable(found))

    def check_always_truthy(self, name: str) -> bool:
        lineage = self.list_lineage(name)
        if lineage.difference(self.classes, TRUTHY_TYPES):
            return False

        methods = (info.method_nodes for info in self.list_classes(lineage))
        defined = (node.name for node in itertools.chain.from_iterable(methods))
        return TRUTH_METHODS.isdisjoint(defined)

    def pick_class(self, declared: DeclaredType) -> ClassInfo | None:
        candidates = self.list_classes(declared.members)
        return candidates[0] if len(candidates) == 1 else None

    def list_resolved_bases(self, info: ClassInfo) -> Sequence[ClassInfo]:
        declared = (DeclaredType(members=frozenset((base,))) for base in info.base_names)
        resolved = filter(None, map(self.pick_class, declared))
        return tuple(resolved)

    def list_sole_classes(self) -> Iterator[ClassInfo]:
        declared = (DeclaredType(members=frozenset((name,))) for name in self.classes)
        return filter(None, map(self.pick_class, declared))


def map_literal_flags(info: ClassInfo) -> dict[str, bool]:
    literal = list_literal_fields(info)
    return {name: name in literal for name in map_member_annotations(info)}


def drop_name(order: Sequence[str], chosen: str) -> Sequence[str]:
    return tuple(name for name in order if name != chosen)


def pick_next_name(orders: Sequence[Sequence[str]]) -> str | None:
    tails = (order[TAIL] for order in orders)
    blocked = set(itertools.chain.from_iterable(tails))
    heads = (order[HEAD] for order in orders)
    return next((head for head in heads if head not in blocked), None)


def merge_orders(orders: Sequence[Sequence[str]]) -> Sequence[str] | None:
    pending = tuple(filter(None, orders))
    if not pending:
        return ()

    chosen = pick_next_name(pending)
    if chosen is None:
        return None

    advanced = tuple(drop_name(order, chosen) for order in pending)
    rest = merge_orders(advanced)
    return None if rest is None else (chosen, *rest)


def resolve_order(
    info: ClassInfo, lineage: ClassLineage, path: frozenset[str]
) -> Sequence[str] | None:
    if info.name in path:
        return None

    bases = lineage.list_resolved_bases(info)
    walked = path.union((info.name,))
    orders = tuple(resolve_order(base, lineage, walked) for base in bases)
    resolved = tuple(filter(None, orders))
    if len(resolved) != len(orders):
        return None

    names = tuple(map(NAME_KEY, bases))
    merged = merge_orders((*resolved, names))
    return None if merged is None else (info.name, *merged)


def read_literal_lineage(info: ClassInfo, lineage: ClassLineage) -> frozenset[str]:
    order = resolve_order(info, lineage, frozenset())
    if order is None:
        return frozenset()

    classes = lineage.list_classes(order)
    flags = ChainMap(*map(map_literal_flags, classes))
    return frozenset(name for name, literal in flags.items() if literal)


def build_class_lineage(classes: Sequence[ClassInfo]) -> ClassLineage:
    bases: dict[str, set[str]] = {}
    subclasses: dict[str, set[str]] = {}
    for info in classes:
        bases.setdefault(info.name, set()).update(info.base_names)
        for base in info.base_names:
            subclasses.setdefault(base, set()).add(info.name)
    return ClassLineage(classes=group_by(classes, NAME_KEY), bases=bases, subclasses=subclasses)


@dataclass(frozen=True, slots=True, kw_only=True)
class Binding:
    name: str
    line: int
    annotation: ast.expr | None = None
    value: ast.expr | None = None


def read_binding(node: ast.AST) -> Binding | None:
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return Binding(name=node.target.id, line=node.lineno, annotation=node.annotation)

    if not isinstance(node, ast.Assign):
        return None

    [target, *others] = node.targets
    if others or not isinstance(target, ast.Name):
        return None

    return Binding(name=target.id, line=node.lineno, value=node.value)


def list_settled_bindings(statements: Sequence[ast.stmt]) -> Sequence[Binding]:
    nodes = tuple(walk_statements(statements))
    names = (node for node in nodes if isinstance(node, ast.Name))
    stored = Counter(node.id for node in names if isinstance(node.ctx, ast.Store))
    rebound = {name for name, count in stored.items() if count > SINGLE_BINDING}
    bindings = filter(None, map(read_binding, nodes))
    settled = (item for item in bindings if item.annotation or item.name not in rebound)
    return sorted(settled, key=LINE_KEY)


@dataclass(frozen=True, slots=True, kw_only=True)
class TypeIndex:
    lineage: ClassLineage
    functions: Mapping[str, Sequence[FunctionInfo]] = field(default_factory=dict)

    def infer_call(self, call: ast.Call, known: Mapping[str, DeclaredType]) -> DeclaredType:
        if isinstance(call.func, ast.Attribute):
            owner = self.lineage.pick_class(self.infer_type(call.func.value, known))
            methods = owner.method_nodes if owner else ()
            returns = {node.name: node.returns for node in methods}
            return read_declared_type(returns.get(call.func.attr))

        name = read_tail_name(call.func)
        if name in self.lineage.classes:
            return DeclaredType(members=frozenset((name,)))

        candidates = self.functions.get(name, ())
        returned = candidates[0].node.returns if len(candidates) == 1 else None
        return read_declared_type(returned)

    def infer_type(self, value: ast.expr | None, known: Mapping[str, DeclaredType]) -> DeclaredType:
        if isinstance(value, ast.Name):
            return known.get(value.id, UNDECLARED)

        if isinstance(value, ast.Attribute):
            owner = self.lineage.pick_class(self.infer_type(value.value, known))
            annotations = map_member_annotations(owner) if owner else {}
            return read_declared_type(annotations.get(value.attr))

        if isinstance(value, ast.Call):
            return self.infer_call(value, known)

        return UNDECLARED

    def infer_locals(self, function: FunctionInfo) -> dict[str, DeclaredType]:
        known = read_signature_types(function)
        for binding in list_settled_bindings(function.statements):
            declared = read_declared_type(binding.annotation)
            inferred = declared if declared.members else self.infer_type(binding.value, known)
            known.setdefault(binding.name, inferred)
        return known


def build_type_index(corpus: Corpus) -> TypeIndex:
    plain = (function for function in corpus.code_functions if not function.is_method)
    return TypeIndex(
        lineage=build_class_lineage(corpus.code_classes),
        functions=group_by(plain, NODE_NAME_KEY),
    )
