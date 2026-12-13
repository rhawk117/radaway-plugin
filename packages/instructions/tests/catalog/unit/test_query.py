"""A query matches when every term appears; ruff's settings dump tells which codes are on."""

import pytest
from radaway_instructions.catalog.domain import Query, RuffRule, read_enabled_codes

RULE = RuffRule(
    code='B006',
    name='mutable-argument-default',
    linter='flake8-bugbear',
    summary='Do not use mutable data structures for argument defaults',
    explanation='Defaults are evaluated once, at definition time.',
    preview=False,
    fix_availability='Sometimes',
)


class TestQuery:
    @pytest.fixture
    def shallow(self) -> Query:
        return Query(terms=('mutable', 'DEFAULT'), deep=False)

    @pytest.fixture
    def deep(self) -> Query:
        return Query(terms=('definition time',), deep=True)

    def test_terms_match_case_insensitively(self, shallow: Query) -> None:
        assert shallow.check_rule(RULE)

    def test_explanations_are_searched_only_when_deep(self, deep: Query) -> None:
        explained = Query(terms=('definition time',), deep=False)
        assert deep.check_rule(RULE)
        assert not explained.check_rule(RULE)

    def test_a_rule_without_a_code_never_matches(self, shallow: Query) -> None:
        nameless = RuffRule(
            code=None,
            name=RULE.name,
            linter=None,
            summary=RULE.summary,
            explanation='',
            preview=False,
            fix_availability='None',
        )
        assert not shallow.check_rule(nameless)


def test_enabled_codes_are_read_from_the_settings_dump() -> None:
    settings = [
        'linter.rules.enabled = [',
        '\tmutable-argument-default (B006),',
        '\tline-too-long (E501),',
        ']',
    ]
    assert read_enabled_codes(settings) == {'B006', 'E501'}
