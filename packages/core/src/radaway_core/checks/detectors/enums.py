"""Detector for enum members whose values spell out what enum.auto() would produce."""

import ast
from dataclasses import dataclass
from typing import TYPE_CHECKING, TypeGuard

from radaway_core.checks.detectors.domain import Finding
from radaway_core.checks.taxonomy import Principle

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from radaway_core.checks.detectors.domain import Limits
    from radaway_core.source.domain import ClassInfo, Corpus

ENUM_BASES = frozenset(('Enum', 'StrEnum', 'IntEnum', 'Flag', 'IntFlag'))
STRING_BASES = frozenset(('StrEnum',))
FLAG_BASES = frozenset(('Flag', 'IntFlag'))
FIRST_COUNT = 1
FLAG_RADIX = 2
FEWEST_MEMBERS = 2


@dataclass(slots=True, frozen=True, kw_only=True)
class EnumMember:
    name: str
    value: object


def check_member(statement: ast.stmt) -> TypeGuard[ast.Assign]:
    return isinstance(statement, ast.Assign) and isinstance(statement.value, ast.Constant)


def read_member(assignment: ast.Assign) -> EnumMember:
    names = ', '.join(map(ast.unparse, assignment.targets))
    return EnumMember(name=names, value=ast.literal_eval(assignment.value))


def list_lowered_names(members: Sequence[EnumMember]) -> Sequence[object]:
    return tuple(member.name.lower() for member in members)


def list_flag_values(members: Sequence[EnumMember]) -> Sequence[object]:
    return tuple(FLAG_RADIX**position for position, _ in enumerate(members))


def list_counted_values(members: Sequence[EnumMember]) -> Sequence[object]:
    return tuple(position for position, _ in enumerate(members, start=FIRST_COUNT))


@dataclass(slots=True, frozen=True, kw_only=True)
class EnumBody:
    info: ClassInfo
    members: Sequence[EnumMember] = ()

    @property
    def bases(self) -> frozenset[str]:
        return frozenset(self.info.base_names)

    def derive_auto_values(self) -> Sequence[object]:
        if self.bases & STRING_BASES:
            return list_lowered_names(self.members)

        if self.bases & FLAG_BASES:
            return list_flag_values(self.members)

        return list_counted_values(self.members)

    def check_spelled(self) -> bool:
        values = tuple(member.value for member in self.members)
        if len(values) < FEWEST_MEMBERS:
            return False
        return values == self.derive_auto_values()


def read_enum_body(info: ClassInfo) -> EnumBody:
    assignments = filter(check_member, info.node.body)
    members = tuple(map(read_member, assignments))
    return EnumBody(info=info, members=members)


def check_enum_bases(bases: Sequence[str]) -> bool:
    return not ENUM_BASES.isdisjoint(bases)


@dataclass(slots=True, frozen=True, kw_only=True)
class SpelledEnumValues:
    limits: Limits

    name: str = 'enum-spelled-values'
    principle: Principle = Principle.DRY

    def find_problems(self, corpus: Corpus) -> Iterator[Finding]:
        enums = (info for info in corpus.code_classes if check_enum_bases(info.base_names))
        spelled = filter(EnumBody.check_spelled, map(read_enum_body, enums))
        return map(self.describe_enum, spelled)

    def describe_enum(self, body: EnumBody) -> Finding:
        count = len(body.members)
        summary = (
            f'{body.info.name} spells out all {count} values enum.auto() would produce; '
            'use auto() so a new member cannot get the pattern wrong'
        )
        return Finding(detector=self.name, summary=summary, measure=count, sites=(body.info.site,))
