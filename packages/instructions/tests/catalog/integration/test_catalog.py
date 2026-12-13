"""The catalog asks the repository's own ruff, and says so when a linter cannot answer."""

import shutil
from typing import TYPE_CHECKING

import pytest
from radaway_instructions.catalog import LintRepository, Query, create_catalog_router
from radaway_instructions.errors import EslintMissingError, LinterMissingError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_instructions.catalog import CatalogRouter, Match

RUFF_CONFIG = """[lint]
select = ["B006", "PLR0913"]

[lint.pylint]
max-args = 4
"""


def map_enabled(matches: Sequence[Match]) -> dict[str, bool]:
    return {match.identifier: match.enabled for match in matches}


class TestCatalog:
    @pytest.fixture
    def repository(self, tmp_path: Path) -> LintRepository:
        tmp_path.joinpath('ruff.toml').write_text(RUFF_CONFIG, encoding='utf-8')
        tmp_path.joinpath('app.py').write_text('VALUE = 1\n', encoding='utf-8')
        return LintRepository(root=tmp_path)

    @pytest.fixture
    def router(self) -> CatalogRouter:
        return create_catalog_router()

    def test_a_selected_rule_is_marked_enabled(
        self, router: CatalogRouter, repository: LintRepository
    ) -> None:
        query = Query(terms=('mutable', 'default'), deep=False)
        matches = router.dispatch('ruff-rules', repository, query)
        enabled = map_enabled(matches)
        assert enabled['B006'] is True

    def test_a_rule_not_selected_is_found_but_not_enabled(
        self, router: CatalogRouter, repository: LintRepository
    ) -> None:
        query = Query(terms=('print',), deep=False)
        matches = router.dispatch('ruff-rules', repository, query)
        enabled = map_enabled(matches)
        assert enabled['T201'] is False

    def test_a_setting_reports_its_current_value(
        self, router: CatalogRouter, repository: LintRepository
    ) -> None:
        query = Query(terms=('max_args',), deep=False)
        [found] = router.dispatch('ruff-settings', repository, query)
        assert found.identifier == 'linter.pylint.max_args'
        assert found.title == '4'

    def test_a_missing_linter_is_named_not_treated_as_no_rule(
        self, router: CatalogRouter, repository: LintRepository, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv('PATH', str(repository.root))
        with pytest.raises(LinterMissingError, match='ruff is not on PATH'):
            router.dispatch('ruff-rules', repository, Query(terms=('print',), deep=False))

    def test_eslint_missing_from_the_repository_is_named(
        self, router: CatalogRouter, repository: LintRepository
    ) -> None:
        if shutil.which('node') is None:
            pytest.skip('node is not installed')
        with pytest.raises(EslintMissingError):
            router.dispatch('eslint-rules', repository, Query(terms=('quotes',), deep=False))
