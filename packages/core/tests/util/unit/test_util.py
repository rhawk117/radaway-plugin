"""Exit codes and JSON the packages share."""

import json

from hypothesis import given
from hypothesis import strategies as st
from radaway_core.util import check_exit_succeeded, format_json

documents = st.dictionaries(st.text(min_size=1, max_size=8), st.integers() | st.text(max_size=8))


@given(code=st.integers(min_value=-255, max_value=255))
def test_only_exit_code_zero_succeeds(code: int) -> None:
    assert check_exit_succeeded(code) is (code == 0)


@given(document=documents)
def test_formatted_json_reads_back_unchanged(document: dict[str, int | str]) -> None:
    assert json.loads(format_json(document)) == document
