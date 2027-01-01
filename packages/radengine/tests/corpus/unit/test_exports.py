"""A file is export-only when it holds imports, a docstring and an __all__ list and no more."""

import ast

from hypothesis import given
from hypothesis import strategies as st
from radaway_radengine.corpus.exports import check_export_only


class TestExportOnly:
    export_lines = st.sampled_from((
        '"""What the package offers."""',
        'import os',
        'from pkg.orders import Order',
        "__all__ = ('Order',)",
        "__all__: tuple[str, ...] = ('Order',)",
        "__all__ += ('Invoice',)",
        'if TYPE_CHECKING:\n    from pkg.orders import Order',
        'if READY:\n    import json\nelse:\n    import csv',
    ))
    working_lines = st.sampled_from((
        'LIMIT = 3',
        'LIMIT: int = 3',
        'LIMIT += 1',
        'print(LIMIT)',
        'def load():\n    import os',
        'class Order:\n    pass',
        'if READY:\n    LIMIT = 3',
        'for __all__ in ():\n    pass',
    ))

    @given(lines=st.lists(export_lines))
    def test_a_file_that_passes_names_on_is_export_only(self, lines: list[str]) -> None:
        text = '\n'.join(lines)
        assert check_export_only(ast.parse(text).body)

    @given(before=st.lists(export_lines), line=working_lines, after=st.lists(export_lines))
    def test_one_working_statement_makes_it_code(
        self, before: list[str], line: str, after: list[str]
    ) -> None:
        text = '\n'.join((*before, line, *after))
        assert not check_export_only(ast.parse(text).body)
