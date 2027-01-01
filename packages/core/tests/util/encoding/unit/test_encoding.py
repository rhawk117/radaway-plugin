"""JSON the way every command prints it."""

import json

from hypothesis import given
from hypothesis import strategies as st
from radaway_core.util.encoding import format_json

documents = st.dictionaries(st.text(min_size=1, max_size=8), st.integers() | st.text(max_size=8))


@given(document=documents)
def test_formatted_json_reads_back_unchanged(document: dict[str, int | str]) -> None:
    assert json.loads(format_json(document)) == document
