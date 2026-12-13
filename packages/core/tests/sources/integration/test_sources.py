"""Only real files ending in .py are Python files, however deep they lie."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.sources import find_python_files
from radaway_testkit.files import write_file

if TYPE_CHECKING:
    from pathlib import Path


class TestFindPythonFiles:
    @pytest.fixture
    def package(self, tmp_path: Path) -> Path:
        write_file(tmp_path.joinpath('nested', 'found.py'), 'total = 1\n')
        write_file(tmp_path.joinpath('notes.md'), 'total = 1\n')
        tmp_path.joinpath('folder.py').mkdir()
        tmp_path.joinpath('dangling.py').symlink_to('gone.py')
        tmp_path.joinpath('alias.py').symlink_to('nested/found.py')
        return tmp_path

    def test_only_files_are_found(self, package: Path) -> None:
        names = {path.name for path in find_python_files(package)}
        assert names == {'found.py', 'alias.py'}
