"""Wire values the report reads from other tools and prints for the agent."""

from collections.abc import Sequence

import msgspec

INSTRUCTION_KIND = 'instruction'


class InstructionItem(msgspec.Struct, frozen=True, kw_only=True):
    identifier: str
    file: str
    line: int
    heading: str
    summary: str = msgspec.field(name='text')
    apply_to: str
    kind: str = INSTRUCTION_KIND

    @property
    def note(self) -> str:
        scope = f'; applies to {self.apply_to}' if self.apply_to else ''
        return f'under "{self.heading}"{scope}'


class ReportState(msgspec.Struct, frozen=True, kw_only=True):
    report: str
    kind: str
    findings: dict[str, Sequence[str]] = msgspec.field(default_factory=dict)
    sections_missing: Sequence[str] = ()
    problems: Sequence[str] = ()
