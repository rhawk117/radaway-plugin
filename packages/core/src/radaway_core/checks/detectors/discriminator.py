"""The scattered-discriminator detector: one attribute switched on at many sites."""

import ast
import itertools
import operator
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, TypeIs

from radaway_core.checks.detectors.domain import Finding, keep_crowded
from radaway_core.checks.taxonomy import Principle
from radaway_core.source.declared import build_class_lineage, build_type_index
from radaway_core.source.literals import find_declaring_name, read_literal_lineage
from radaway_core.source.scope import check_named, walk_statements
from radaway_core.util.grouping import group_by

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from radaway_core.checks.detectors.domain import Limits
    from radaway_core.source.declared import DeclaredType, TypeIndex
    from radaway_core.source.domain import (
        ClassInfo,
        Corpus,
        FunctionInfo,
        Site,
        SourceFile,
    )


SINGLE_COMPARISON = 1
SELF_NAME = 'self'
NO_OWNER = ''
VALUE_JOIN = ', '

COLLECTION_TYPES = ast.Tuple | ast.Set | ast.List
SINGLE_OWNER = 1
OWNER_PART = operator.attrgetter('owner')
ATTRIBUTE_KEY = operator.attrgetter('attribute')
OWNED_ATTRIBUTE_KEY = operator.attrgetter('owner', 'attribute')
FOUND_NODE = operator.attrgetter('found.node')
SITE_PART = operator.attrgetter('site')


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


@dataclass(frozen=True, slots=True, kw_only=True)
class TypedScope:
    index: TypeIndex
    source: SourceFile
    known: Mapping[str, DeclaredType] = field(default_factory=dict)

    def build_sighting(self, found: Discrimination) -> Sighting:
        declared = self.index.infer_type(found.receiver, self.known)
        lineage = self.index.lineage
        receiver = lineage.pick_class(declared)
        name = find_declaring_name(receiver, found.attribute, lineage) if receiver else NO_OWNER
        return Sighting(source=self.source, found=found, owner=name)


def list_typed_sightings(index: TypeIndex, function: FunctionInfo) -> Iterator[Sighting]:
    known = index.infer_locals(function)
    scope = TypedScope(index=index, known=known, source=function.source)
    nodes = walk_statements(function.statements)
    found = filter(None, map(read_discrimination, nodes))
    return map(scope.build_sighting, found)


def list_loose_sightings(source: SourceFile, seen: frozenset[ast.AST]) -> Iterator[Sighting]:
    nodes = (node for node in ast.walk(source.tree) if node not in seen)
    found = filter(None, map(read_discrimination, nodes))
    return (Sighting(source=source, found=item) for item in found)


def list_sightings(corpus: Corpus) -> Sequence[Sighting]:
    index = build_type_index(corpus)
    listed = map(list_typed_sightings, itertools.repeat(index), corpus.code_functions)
    typed = tuple(itertools.chain.from_iterable(listed))
    seen = frozenset(map(FOUND_NODE, typed))
    loose = map(list_loose_sightings, corpus.code_files, itertools.repeat(seen))
    return typed + tuple(itertools.chain.from_iterable(loose))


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
        sightings = list_sightings(corpus)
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
