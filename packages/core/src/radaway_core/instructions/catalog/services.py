"""Searches one catalog: ruff's rules or ruff's current settings."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from radaway_core.instructions.catalog.domain import (
    SETTING_LINE,
    describe_setting,
    read_enabled_codes,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.instructions.catalog.domain import CatalogTool, Match, Query
    from radaway_core.instructions.catalog.store import LintRepository

KEY_GROUP = 'key'


@runtime_checkable
class CatalogSearch(Protocol):
    def search(self, repository: LintRepository, query: Query) -> Sequence[Match]: ...


@dataclass(slots=True, kw_only=True, frozen=True)
class RuffRuleSearch:
    def search(self, repository: LintRepository, query: Query) -> Sequence[Match]:
        enabled = read_enabled_codes(repository.read_ruff_settings())
        source = repository.describe_ruff()
        found = filter(query.check_rule, repository.load_ruff_rules())
        return tuple(
            rule.describe_match(source=source, enabled=rule.code in enabled) for rule in found
        )


@dataclass(slots=True, kw_only=True, frozen=True)
class RuffSettingSearch:
    def search(self, repository: LintRepository, query: Query) -> Sequence[Match]:
        source = repository.describe_ruff()
        lines = map(SETTING_LINE.match, repository.read_ruff_settings())
        settings = filter(None, lines)
        wanted = tuple(found for found in settings if query.check_match(found[KEY_GROUP]))
        return tuple(describe_setting(found, source) for found in wanted)


type CatalogSearches = dict[CatalogTool, CatalogSearch]


@dataclass(slots=True, kw_only=True, frozen=True)
class CatalogRouter:
    searches: CatalogSearches = field(default_factory=dict)

    def dispatch(
        self, tool: CatalogTool, repository: LintRepository, query: Query
    ) -> Sequence[Match]:
        return self.searches[tool].search(repository, query)


def create_catalog_router() -> CatalogRouter:
    searches: CatalogSearches = {
        'ruff-rules': RuffRuleSearch(),
        'ruff-settings': RuffSettingSearch(),
    }
    return CatalogRouter(searches=searches)
