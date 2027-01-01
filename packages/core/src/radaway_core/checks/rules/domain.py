"""A rule hit as ast-grep reports it."""

from pathlib import Path

import msgspec

WORD_SEPARATOR = '_'


class Position(msgspec.Struct, frozen=True, kw_only=True):
    line: int


class Span(msgspec.Struct, frozen=True, kw_only=True):
    start: Position


class RuleHit(msgspec.Struct, frozen=True, kw_only=True):
    rule_id: str = msgspec.field(name='ruleId')
    severity: str
    file: str
    range: Span
    message: str
    text: str = ''

    @property
    def first_word(self) -> str:
        word, _, _ = self.text.partition(WORD_SEPARATOR)
        return word

    @property
    def line(self) -> int:
        return self.range.start.line + 1

    @property
    def path(self) -> Path:
        return Path(self.file).resolve()
