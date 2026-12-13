"""Wire values the report reads from other tools and prints for the agent."""

from collections.abc import Sequence

import msgspec


class InstructionItem(msgspec.Struct, frozen=True, kw_only=True):
    identifier: str
    file: str
    line: int
    heading: str
    text: str
    apply_to: str


class ReportState(msgspec.Struct, frozen=True, kw_only=True):
    report: str
    kind: str
    findings: dict[str, Sequence[str]] = msgspec.field(default_factory=dict)
    sections_missing: Sequence[str] = ()
    problems: Sequence[str] = ()
