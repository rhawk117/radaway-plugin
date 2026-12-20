"""Detectors for knowledge spread across call sites instead of owned by a type."""

import ast
import itertools
import operator
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, TypeIs

from radaway_core.grouping import group_by
from radaway_core.taxonomy import Principle

from radaway_radengine.corpus.declared import (
    build_class_lineage,
    build_type_index,
    read_literal_lineage,
)
from radaway_radengine.corpus.scope import check_named, walk_statements
from radaway_radengine.detectors.domain import Finding, keep_crowded

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_radengine.corpus.declared import DeclaredType, TypeIndex
    from radaway_radengine.corpus.domain import ClassInfo, Corpus, FunctionInfo, Site, SourceFile
    from radaway_radengine.detectors.domain import Limits


TYPED_DICT_BASE = 'TypedDict'
SINGLE_COMPARISON = 1
SELF_NAME = 'self'
NO_OWNER = ''
GET_METHOD = 'get'
VALUE_JOIN = ', '
NAME_JOIN = ', '
MODULE_JOIN = ', '

COLLECTION_TYPES = ast.Tuple | ast.Set | ast.List
SINGLE_OWNER = 1
OWNER_PART = operator.attrgetter('owner')
ATTRIBUTE_KEY = operator.attrgetter('attribute')
OWNED_ATTRIBUTE_KEY = operator.attrgetter('owner', 'attribute')
CLUMP_KEY = operator.attrgetter('clump_key')
CARRIERS_KEY = operator.attrgetter('carriers_key')
NAMES_PART = operator.attrgetter('names')
FUNCTION_PART = operator.attrgetter('function')
KEY_PART = operator.attrgetter('key')
USERS_KEY = operator.attrgetter('users_key')
USES_PART = operator.attrgetter('uses')
RECEIVER_PART = operator.attrgetter('receiver')
SITE_PART = operator.attrgetter('site')
SITE_ORDER = operator.attrgetter('file', 'line')


def is_text_constant(node: ast.AST) -> TypeIs[ast.Constant]:
    return isinstance(node, ast.Constant) and isinstance(node.value, str)


def read_literals(expression: ast.expr) -> Sequence[str]:
    elements = expression.elts if isinstance(expression, COLLECTION_TYPES) else (expression,)
    return tuple(repr(element.value) for element in elements if is_text_constant(element))


@dataclass(frozen=True, slots=True, kw_only=True)
class Discrimination:
    attribute: str
    values: str
    node: ast.AST
    receiver: ast.expr


def check_shared_attribute(side: ast.expr) -> TypeIs[ast.Attribute]:
    if not isinstance(side, ast.Attribute):
        return False

    return not check_named(side.value, SELF_NAME)


def read_compared(node: ast.Compare) -> Discrimination | None:
    if len(node.ops) != SINGLE_COMPARISON:
        return None

    [right] = node.comparators
    sides = (node.left, right)
    shared = next((side for side in sides if check_shared_attribute(side)), None)
    literals = itertools.chain.from_iterable(map(read_literals, sides))
    values = VALUE_JOIN.join(literals)
    if shared is None:
        return None

    if not values:
        return None

    return Discrimination(attribute=shared.attr, values=values, node=node, receiver=shared.value)


def read_matched(node: ast.Match) -> Discrimination | None:
    patterns = (case.pattern for case in node.cases)
    values = tuple(
        ast.unparse(pattern.value)
        for pattern in patterns
        if isinstance(pattern, ast.MatchValue) and is_text_constant(pattern.value)
    )
    if not values or not check_shared_attribute(node.subject):
        return None

    return Discrimination(
        attribute=node.subject.attr,
        values=VALUE_JOIN.join(values),
        node=node,
        receiver=node.subject.value,
    )


def read_discrimination(node: ast.AST) -> Discrimination | None:
    if isinstance(node, ast.Compare):
        return read_compared(node)

    if isinstance(node, ast.Match):
        return read_matched(node)

    return None


@dataclass(frozen=True, slots=True, kw_only=True)
class Sighting:
    source: SourceFile
    found: Discrimination
    owner: str = NO_OWNER

    @property
    def attribute(self) -> str:
        return self.found.attribute

    @property
    def site(self) -> Site:
        return self.source.locate_node(self.found.node)


def build_sighting(
    source: SourceFile, owners: Mapping[ast.expr, str], found: Discrimination
) -> Sighting:
    owner = owners.get(found.receiver, NO_OWNER)
    return Sighting(source=source, found=found, owner=owner)


def list_sightings(source: SourceFile, owners: Mapping[ast.expr, str]) -> Iterator[Sighting]:
    nodes = ast.walk(source.tree)
    found = filter(None, map(read_discrimination, nodes))
    return map(build_sighting, itertools.repeat(source), itertools.repeat(owners), found)


@dataclass(frozen=True, slots=True, kw_only=True)
class TypedReceiver:
    receiver: ast.expr
    owner: str


def read_typed_receiver(
    index: TypeIndex, known: Mapping[str, DeclaredType], receiver: ast.expr
) -> TypedReceiver | None:
    declared = index.infer_type(receiver, known)
    owner = index.lineage.pick_class(declared)
    return TypedReceiver(receiver=receiver, owner=owner.name) if owner else None


def list_typed_receivers(index: TypeIndex, function: FunctionInfo) -> Iterator[TypedReceiver]:
    known = index.infer_locals(function)
    nodes = walk_statements(function.statements)
    found = filter(None, map(read_discrimination, nodes))
    receivers = map(RECEIVER_PART, found)
    typed = map(read_typed_receiver, itertools.repeat(index), itertools.repeat(known), receivers)
    return filter(None, typed)


def map_owners(corpus: Corpus) -> dict[ast.expr, str]:
    index = build_type_index(corpus)
    listed = map(list_typed_receivers, itertools.repeat(index), corpus.code_functions)
    typed = itertools.chain.from_iterable(listed)
    return {item.receiver: item.owner for item in typed}


def map_sole_owners(sightings: Sequence[Sighting]) -> dict[str, str]:
    typed = filter(OWNER_PART, sightings)
    by_attribute = group_by(typed, ATTRIBUTE_KEY)
    owners = {name: set(map(OWNER_PART, found)) for name, found in by_attribute.items()}
    sole = {name: names for name, names in owners.items() if len(names) == SINGLE_OWNER}
    return {name: next(iter(names)) for name, names in sole.items()}


def join_sole_owner(sighting: Sighting, sole_owners: Mapping[str, str]) -> Sighting:
    if sighting.owner:
        return sighting

    owner = sole_owners.get(sighting.attribute, NO_OWNER)
    return replace(sighting, owner=owner)


@dataclass(frozen=True, slots=True, kw_only=True)
class LiteralFields:
    by_owner: Mapping[str, frozenset[str]] = field(default_factory=dict)

    def declares(self, sighting: Sighting) -> bool:
        return sighting.attribute in self.by_owner.get(sighting.owner, frozenset())


def read_literal_fields(classes: Sequence[ClassInfo]) -> LiteralFields:
    lineage = build_class_lineage(classes)
    by_owner = {
        info.name: read_literal_lineage(info, lineage) for info in lineage.list_sole_classes()
    }
    return LiteralFields(by_owner=by_owner)


@dataclass(frozen=True, slots=True, kw_only=True)
class ScatteredDiscriminator:
    limits: Limits

    name: str = 'scattered-discriminator'
    principle: Principle = Principle.TELL_DONT_ASK

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        sightings = self.list_free_sightings(corpus)
        grouped = group_by(sightings, OWNED_ATTRIBUTE_KEY)
        scattered = keep_crowded(grouped, self.limits.scatter_sites)
        return map(self.describe_attribute, scattered.values())

    def list_free_sightings(self, corpus: Corpus) -> Iterator[Sighting]:
        owners = map_owners(corpus)
        listed = map(list_sightings, corpus.code_files, itertools.repeat(owners))
        sightings = tuple(itertools.chain.from_iterable(listed))
        sole_owners = map_sole_owners(sightings)
        literal = read_literal_fields(corpus.code_classes)
        typed_kept = itertools.filterfalse(literal.declares, sightings)
        return map(join_sole_owner, typed_kept, itertools.repeat(sole_owners))

    def describe_attribute(self, found: Sequence[Sighting]) -> Finding:
        first, *_ = found
        attribute = f'{first.owner}.{first.attribute}'
        sites = tuple(map(SITE_PART, found))
        files = len({site.file for site in sites})
        values = sorted({sighting.found.values for sighting in found})
        summary = (
            f'{attribute} is switched on at {len(found)} sites in {files} files, values {values}'
        )
        return Finding(detector=self.name, summary=summary, measure=len(found), sites=sites)


@dataclass(frozen=True, slots=True, kw_only=True)
class Carrier:
    function: FunctionInfo
    names: frozenset[str] = frozenset()

    @property
    def clump_key(self) -> str:
        return NAME_JOIN.join(sorted(self.names))


@dataclass(frozen=True, slots=True, kw_only=True)
class Clump:
    names: frozenset[str] = frozenset()
    functions: Sequence[FunctionInfo] = ()

    @property
    def carriers_key(self) -> str:
        return NAME_JOIN.join(sorted(function.qualified_name for function in self.functions))


def build_clump(carriers: Sequence[Carrier]) -> Clump:
    names = frozenset().union(*map(NAMES_PART, carriers))
    functions = tuple(map(FUNCTION_PART, carriers))
    return Clump(names=names, functions=functions)


@dataclass(frozen=True, slots=True, kw_only=True)
class DataClumps:
    limits: Limits

    name: str = 'data-clumps'
    principle: Principle = Principle.DRY

    def list_carriers(self, function: FunctionInfo) -> Iterator[Carrier]:
        groups = itertools.combinations(sorted(function.parameters), self.limits.clump_size)
        return (Carrier(names=frozenset(group), function=function) for group in groups)

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        widest = self.limits.clump_max_params
        sized = (
            function for function in corpus.code_functions if len(function.parameters) <= widest
        )
        carriers = itertools.chain.from_iterable(map(self.list_carriers, sized))
        shared = keep_crowded(group_by(carriers, CLUMP_KEY), self.limits.clump_functions)
        clumps = map(build_clump, shared.values())
        return map(self.describe_clumps, group_by(clumps, CARRIERS_KEY).values())

    def describe_clumps(self, clumps: Sequence[Clump]) -> Finding:
        first, *_ = clumps
        merged = frozenset().union(*map(NAMES_PART, clumps))
        names = NAME_JOIN.join(sorted(merged))
        count = len(first.functions)
        summary = f'parameters {names} travel together through {count} functions'
        sites = sorted((function.site for function in first.functions), key=SITE_ORDER)
        return Finding(detector=self.name, summary=summary, measure=count, sites=sites)


@dataclass(frozen=True, slots=True, kw_only=True)
class KeyUse:
    key: str
    module: str
    site: Site


def read_literal_key(node: ast.AST) -> ast.expr | None:
    if isinstance(node, ast.Subscript):
        return node.slice
    fetched = isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    if fetched and node.func.attr == GET_METHOD:
        return next(iter(node.args), None)
    return None


def read_key_use(node: ast.AST, source: SourceFile) -> KeyUse | None:
    key = read_literal_key(node)
    if not isinstance(key, ast.Constant):
        return None

    if not isinstance(key.value, str):
        return None
    return KeyUse(key=key.value, module=source.module, site=source.locate_node(node))


def read_key_uses(source: SourceFile) -> Iterator[KeyUse]:
    uses = map(read_key_use, ast.walk(source.tree), itertools.repeat(source))
    return filter(None, uses)


def read_field_names(body: Sequence[ast.stmt]) -> Iterator[str]:
    annotated = (statement for statement in body if isinstance(statement, ast.AnnAssign))
    return (node.target.id for node in annotated if isinstance(node.target, ast.Name))


def list_declared_keys(classes: Sequence[ClassInfo]) -> set[str]:
    fields = (
        read_field_names(info.node.body) for info in classes if TYPED_DICT_BASE in info.base_names
    )
    return set(itertools.chain.from_iterable(fields))


@dataclass(frozen=True, slots=True, kw_only=True)
class KeySchema:
    key: str
    uses: Sequence[KeyUse] = ()

    @property
    def modules(self) -> frozenset[str]:
        return frozenset(use.module for use in self.uses)

    @property
    def users_key(self) -> str:
        return MODULE_JOIN.join(sorted(self.modules))


@dataclass(frozen=True, slots=True, kw_only=True)
class ImplicitSchema:
    limits: Limits

    name: str = 'implicit-schema'
    principle: Principle = Principle.FAIL_FAST

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        declared = list_declared_keys(corpus.classes)
        uses = itertools.chain.from_iterable(map(read_key_uses, corpus.code_files))
        undeclared = (use for use in uses if use.key not in declared)
        schemas = (
            KeySchema(key=key, uses=found) for key, found in group_by(undeclared, KEY_PART).items()
        )
        shared = group_by(schemas, USERS_KEY)
        inspected = map(self.inspect_schemas, shared.values())
        return filter(None, inspected)

    def inspect_schemas(self, schemas: Sequence[KeySchema]) -> Finding | None:
        first, *_ = schemas
        users = first.modules
        keys = tuple(map(KEY_PART, schemas))
        narrow = len(users) < self.limits.schema_modules
        if narrow or len(keys) < self.limits.schema_keys:
            return None
        uses = itertools.chain.from_iterable(map(USES_PART, schemas))
        sites = tuple(map(SITE_PART, uses))
        return self.describe_schema(users, keys, sites)

    def describe_schema(
        self, users: frozenset[str], keys: Sequence[str], found: Sequence[Site]
    ) -> Finding:
        summary = (
            f'keys {sorted(keys)} are indexed in {len(users)} '
            f'modules {sorted(users)} with no declared type'
        )
        return Finding(detector=self.name, summary=summary, measure=len(found), sites=found)
