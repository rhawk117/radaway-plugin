"""Which fields of a class are declared Literal, read through its resolved lineage."""

import ast
import itertools
from collections import ChainMap
from typing import TYPE_CHECKING

from radaway_radengine.corpus.declared import NAME_KEY, list_union_members, map_member_annotations
from radaway_radengine.corpus.scope import read_tail_name

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_radengine.corpus.declared import ClassLineage
    from radaway_radengine.corpus.domain import ClassInfo

LITERAL_TYPE = 'Literal'


def check_literal_member(member: ast.expr, aliases: frozenset[str]) -> bool:
    if isinstance(member, ast.Name):
        return member.id in aliases

    return isinstance(member, ast.Subscript) and read_tail_name(member) == LITERAL_TYPE


def check_literal(members: Sequence[ast.expr], aliases: frozenset[str]) -> bool:
    checked = (check_literal_member(member, aliases) for member in members)
    return bool(members) and all(checked)


def list_alias_targets(node: ast.stmt) -> Sequence[ast.expr]:
    if isinstance(node, ast.TypeAlias):
        return (node.name,)

    if isinstance(node, ast.AnnAssign):
        return (node.target,)

    return tuple(node.targets) if isinstance(node, ast.Assign) else ()


def check_literal_alias(node: ast.stmt) -> bool:
    if not isinstance(node, ast.TypeAlias | ast.AnnAssign | ast.Assign):
        return False

    if node.value is None:
        return False

    members = list_union_members(node.value)
    return check_literal(members, frozenset())


def read_literal_aliases(body: Sequence[ast.stmt]) -> frozenset[str]:
    aliases = filter(check_literal_alias, body)
    targets = itertools.chain.from_iterable(map(list_alias_targets, aliases))
    return frozenset(target.id for target in targets if isinstance(target, ast.Name))


def list_literal_fields(info: ClassInfo) -> frozenset[str]:
    aliases = read_literal_aliases(info.source.tree.body)
    annotations = map_member_annotations(info)
    literal = (
        name
        for name, annotation in annotations.items()
        if annotation is not None and check_literal(list_union_members(annotation), aliases)
    )
    return frozenset(literal)


def map_literal_flags(info: ClassInfo) -> dict[str, bool]:
    literal = list_literal_fields(info)
    return {name: name in literal for name in map_member_annotations(info)}


def drop_name(order: Sequence[str], chosen: str) -> Sequence[str]:
    return tuple(name for name in order if name != chosen)


def pick_next_name(orders: Sequence[Sequence[str]]) -> str | None:
    tails = (tail for _, *tail in orders)
    blocked = set(itertools.chain.from_iterable(tails))
    heads = (head for head, *_ in orders)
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


def list_ordered_classes(order: Sequence[str] | None, lineage: ClassLineage) -> Sequence[ClassInfo]:
    return () if order is None else lineage.list_classes(order)


def find_declaring_name(info: ClassInfo, attribute: str, lineage: ClassLineage) -> str:
    order = resolve_order(info, lineage, frozenset())
    classes = list_ordered_classes(order, lineage)
    declaring = next((item for item in classes if attribute in map_member_annotations(item)), None)
    return declaring.name if declaring else info.name


def read_literal_lineage(info: ClassInfo, lineage: ClassLineage) -> frozenset[str]:
    order = resolve_order(info, lineage, frozenset())
    classes = list_ordered_classes(order, lineage)
    flags = ChainMap(*map(map_literal_flags, classes))
    return frozenset(name for name, literal in flags.items() if literal)
