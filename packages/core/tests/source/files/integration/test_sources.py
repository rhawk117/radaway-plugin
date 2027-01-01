"""Only real files ending in .py are Python files, and no two of them share a name."""

from pathlib import Path

import pytest
from radaway_core.source.files import find_python_files, open_source_roots
from radaway_testkit.files import write_file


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

    def test_a_file_is_found_at_its_own_path(self, package: Path) -> None:
        [found] = find_python_files(package.joinpath('nested', 'found.py'))
        assert found.name == 'found.py'

    def test_a_file_of_another_kind_is_not_python(self, package: Path) -> None:
        notes = package.joinpath('notes.md')
        assert not tuple(find_python_files(notes))


class TestSourceRoots:
    repository = Path('/repo')
    core_tests = repository.joinpath('packages', 'core', 'tests')
    cli_tests = repository.joinpath('packages', 'cli', 'tests')

    def test_a_file_is_named_from_its_own_folder(self) -> None:
        package = self.repository.joinpath('src', 'shop')
        root, _ = open_source_roots((package, self.core_tests))
        assert root.name_file(package.joinpath('totals.py')) == 'shop/totals.py'

    @pytest.mark.regression
    def test_files_of_folders_with_one_name_are_named_apart(self) -> None:
        core, cli = open_source_roots((self.core_tests, self.cli_tests))
        assert core.name_file(self.core_tests.joinpath('conftest.py')) == 'core/tests/conftest.py'
        assert cli.name_file(self.cli_tests.joinpath('conftest.py')) == 'cli/tests/conftest.py'
