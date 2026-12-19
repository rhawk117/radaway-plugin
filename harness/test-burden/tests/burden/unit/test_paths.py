"""The NPATH of a measured body matches the paths its statements add up to."""

import math
from types import MappingProxyType
from typing import TYPE_CHECKING

import pytest
from hypothesis import given
from hypothesis import strategies as st
from radaway_testkit.burden import measure_body

if TYPE_CHECKING:
    from collections.abc import Sequence


PATH_SHAPES = MappingProxyType({
    'if flag:\n    pass': 2,
    'if a:\n    pass\nelif b:\n    pass': 3,
    'if a and b:\n    pass': 3,
    'for item in items:\n    pass': 2,
    'while flag:\n    pass': 2,
    'for item in items:\n    if flag:\n        pass': 3,
    'for item in items:\n    pass\nelse:\n    pass': 2,
    'try:\n    pass\nexcept ValueError:\n    pass': 2,
    'try:\n    pass\nexcept ValueError:\n    pass\nexcept KeyError:\n    pass': 3,
    'try:\n    pass\nexcept A:\n    pass\nfinally:\n    if flag:\n        pass': 4,
    'try:\n    pass\nexcept A:\n    pass\nelse:\n    if flag:\n        pass': 3,
    'match flag:\n    case 1:\n        pass\n    case _:\n        pass': 2,
    'match flag:\n    case 1:\n        pass\n    case 2:\n        pass': 3,
    'match flag:\n    case 1:\n        pass\n    case _ if other:\n        pass': 3,
    'match flag:\n    case 1:\n        pass\n    case _ if x:\n        if a:\n            pass': 4,
    'with ctx:\n    if flag:\n        pass': 2,
    'value = 1 if flag else 2': 2,
    'value = (1 if a else 2) + (3 if b else 4)': 3,
    'if (1 if a else 2):\n    pass': 3,
    'value = lambda: 1 if flag else 2': 2,
    'def inner():\n    if flag:\n        pass': 1,
    'class Inner:\n    if flag:\n        pass': 1,
})


class TestPaths:
    sequences = st.lists(st.sampled_from(tuple(PATH_SHAPES)), max_size=4)

    def test_every_shape_has_its_npath(self) -> None:
        failures = {
            snippet
            for snippet, paths in PATH_SHAPES.items()
            if measure_body((snippet,)).burden_bits != pytest.approx(math.log2(paths))
        }
        assert not failures

    @given(snippets=sequences)
    def test_statements_multiply(self, snippets: Sequence[str]) -> None:
        paths = math.prod(PATH_SHAPES[snippet] for snippet in snippets)
        assert measure_body(snippets).burden_bits == pytest.approx(math.log2(paths))
