"""Lint rules and settings as the installed tools describe them, and the terms searched for."""

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import msgspec

if TYPE_CHECKING:
    from collections.abc import Sequence

type CatalogTool = Literal['ruff-rules', 'ruff-settings', 'eslint-rules']

CODE_GROUP = 'code'
SETTING_LINE = re.compile(r'^(?P<key>(?:linter|formatter)\.[\w.\[\]]+) = (?P<value>.*)$')
ENABLED_LINE = re.compile(r'^\t[\w-]+ \((?P<code>[A-Z]+\d+)\),$')


class Match(msgspec.Struct, frozen=True, kw_only=True):
    identifier: str
    title: str
    source: str
    enabled: bool = False
    preview: bool = False
    detail: str = ''


class RuffRule(msgspec.Struct, frozen=True, kw_only=True):
    code: str | None
    name: str
    linter: str | None
    summary: str
    explanation: str
    preview: bool
    fix_availability: str

    @property
    def brief(self) -> str:
        return f'{self.code} {self.name} {self.summary}'

    def describe_match(self, *, source: str, enabled: bool) -> Match:
        return Match(
            identifier=self.code or '',
            title=f'{self.name}: {self.summary}',
            source=source,
            enabled=enabled,
            preview=self.preview,
            detail=f'{self.linter}; fix {self.fix_availability}',
        )


class EslintRule(msgspec.Struct, frozen=True, kw_only=True):
    name: str
    description: str

    @property
    def brief(self) -> str:
        return f'{self.name} {self.description}'

    def describe_match(self, source: str) -> Match:
        return Match(identifier=self.name, title=self.description, source=source)


@dataclass(frozen=True, slots=True, kw_only=True)
class Query:
    terms: Sequence[str] = ()
    deep: bool

    def check_match(self, brief: str, explanation: str = '') -> bool:
        text = f'{brief} {explanation}' if self.deep else brief
        lowered = text.lower()
        return all(term.lower() in lowered for term in self.terms)

    def check_rule(self, rule: RuffRule) -> bool:
        return bool(rule.code) and self.check_match(rule.brief, rule.explanation)


def read_enabled_codes(settings: Sequence[str]) -> set[str]:
    matches = (ENABLED_LINE.match(line) for line in settings)
    return {match.group(CODE_GROUP) for match in matches if match is not None}


def describe_setting(found: re.Match[str], source: str) -> Match:
    return Match(
        identifier=found.group('key'),
        title=found.group('value'),
        source=source,
        enabled=True,
        preview=False,
        detail='current value',
    )
