"""The base revision unpacked into a folder: its own content, modes and links, in scope only."""

import stat
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_core.report.repository import Repository
    from radaway_testkit.repositories import ScratchRepository

LOGO = b'before\0after'


class TestSnapshot:
    @pytest.fixture
    def changed_repository(self, scratch_repository: ScratchRepository) -> ScratchRepository:
        scratch_repository.create({
            'pkg/a.py': 'one\n',
            'pkg/run.sh': 'true\n',
            'other/b.py': 'one\n',
            '.gitattributes': '*.png text\n',
        })
        package = scratch_repository.root.joinpath('pkg')
        package.joinpath('run.sh').chmod(stat.S_IRWXU)
        package.joinpath('logo.png').write_bytes(LOGO)
        package.joinpath('alias.py').symlink_to('a.py')
        package.joinpath('outside.py').symlink_to('../../outside.py')
        scratch_repository.commit_all()
        scratch_repository.write_files({'pkg/a.py': 'two\n', 'pkg/new.py': 'one\n'})
        return scratch_repository

    @pytest.fixture
    def exported(
        self, opened_repository: Repository, tmp_path_factory: pytest.TempPathFactory
    ) -> Path:
        target = tmp_path_factory.mktemp('exported')
        opened_repository.open_snapshot('HEAD', ('pkg',)).export(target)
        return target

    def test_a_file_holds_what_the_base_committed(self, exported: Path) -> None:
        assert exported.joinpath('pkg', 'a.py').read_text(encoding='utf-8') == 'one\n'

    def test_a_binary_file_is_exported_whole(self, exported: Path) -> None:
        assert exported.joinpath('pkg', 'logo.png').read_bytes() == LOGO

    def test_only_the_scope_of_the_base_is_exported(self, exported: Path) -> None:
        exports = set(exported.joinpath('pkg').iterdir())
        [package] = exported.iterdir()
        assert package.name == 'pkg'
        assert {path.name for path in exports} == {'a.py', 'run.sh', 'logo.png', 'alias.py'}

    def test_an_executable_stays_executable(self, exported: Path) -> None:
        mode = exported.joinpath('pkg', 'run.sh').stat().st_mode
        assert mode & stat.S_IXUSR

    def test_a_link_inside_the_scope_stays_a_link(self, exported: Path) -> None:
        link = exported.joinpath('pkg', 'alias.py').readlink()
        assert str(link) == 'a.py'

    def test_a_link_leading_outside_is_left_out(self, exported: Path) -> None:
        assert not exported.joinpath('pkg', 'outside.py').is_symlink()
