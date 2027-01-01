"""A code line is any line that is neither blank nor a comment."""

from hypothesis import given
from hypothesis import strategies as st
from radaway_core.source.lines import check_code_line

blank_lines = st.from_regex(r'[ \t]*', fullmatch=True)
comment_lines = st.from_regex(r'[ \t]*#[^\n]*', fullmatch=True)
code_lines = st.from_regex(r'[ \t]*[a-z_][a-z0-9_ =()]*', fullmatch=True)


@given(line=blank_lines)
def test_a_blank_line_is_not_code(line: str) -> None:
    assert not check_code_line(line)


@given(line=comment_lines)
def test_a_comment_line_is_not_code(line: str) -> None:
    assert not check_code_line(line)


@given(line=code_lines)
def test_a_statement_line_is_code(line: str) -> None:
    assert check_code_line(line)
