"""Which ast-grep arguments a read-only query accepts."""

from typing import TYPE_CHECKING

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from radaway_core.checks.rules.query import (
    LONG_PREFIX,
    QUERY_SUBCOMMANDS,
    REWRITING_FLAGS,
    QueryPolicy,
)

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.checks.rules.errors import QueryRefusedError

WORDS = st.lists(st.from_regex(r'[a-z$()]{1,6}', fullmatch=True), max_size=4)
VALUES = st.from_regex(r'[a-zA-Z$()=]{0,8}', fullmatch=True)
OTHER_WORDS = st.from_regex(r'[a-z]{2,8}', fullmatch=True)
SEARCHING_FLAGS = st.sampled_from(('-l', '-p', '-k', '-A', '--lang=', '--pattern=', '--json='))


def check_other_subcommand(word: str) -> bool:
    return word not in QUERY_SUBCOMMANDS


def attach_value(flag: str, value: str) -> str:
    separator = '=' if flag.startswith(LONG_PREFIX) else ''
    return f'{flag}{separator}{value}'


REWRITING_NAMES = st.sampled_from(sorted(REWRITING_FLAGS))
JOINED_TO_A_VALUE = st.builds(attach_value, REWRITING_NAMES, VALUES)
REWRITING_ARGUMENTS = st.one_of(REWRITING_NAMES, JOINED_TO_A_VALUE)
SEARCHING_ARGUMENTS = st.builds(str.__add__, SEARCHING_FLAGS, VALUES)


@st.composite
def draw_rewriting_query(draw: st.DrawFn) -> Sequence[str]:
    subcommand = draw(st.sampled_from(sorted(QUERY_SUBCOMMANDS)))
    before = draw(WORDS)
    argument = draw(REWRITING_ARGUMENTS)
    after = draw(WORDS)
    return (subcommand, *before, argument, *after)


class TestQueryPolicy:
    def find_problem(self, *tokens: str) -> QueryRefusedError | None:
        policy = QueryPolicy(tokens=tokens)
        return policy.get_query_problem()

    @pytest.mark.regression
    @given(tokens=draw_rewriting_query())
    @example(tokens=('run', '--rewrite=sub($A)')).via('a flag joined to its value was let through')
    @example(tokens=('run', '-Up', 'add($A)')).via('a flag joined to another was let through')
    def test_a_rewriting_flag_anywhere_is_refused(self, tokens: Sequence[str]) -> None:
        assert 'would rewrite files' in str(self.find_problem(*tokens))

    @given(argument=SEARCHING_ARGUMENTS)
    @example(argument='-lrust')
    @example(argument='-pU')
    def test_a_searching_flag_with_its_value_is_accepted(self, argument: str) -> None:
        assert not self.find_problem('run', argument)

    @given(subcommand=OTHER_WORDS.filter(check_other_subcommand), words=WORDS)
    def test_any_other_subcommand_is_refused(self, subcommand: str, words: list[str]) -> None:
        assert 'start with run or scan' in str(self.find_problem(subcommand, *words))

    def test_no_subcommand_is_refused(self) -> None:
        assert 'start with run or scan' in str(self.find_problem())

    @given(words=WORDS)
    def test_a_scan_without_inline_rules_is_refused(self, words: list[str]) -> None:
        assert 'needs --inline-rules' in str(self.find_problem('scan', *words))

    @pytest.mark.regression
    @given(rule=VALUES)
    @example(rule='id: a').via('inline rules joined to their flag were refused')
    def test_inline_rules_joined_to_their_flag_are_accepted(self, rule: str) -> None:
        assert not self.find_problem('scan', f'--inline-rules={rule}')
