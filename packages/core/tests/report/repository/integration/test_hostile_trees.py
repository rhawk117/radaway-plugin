"""Trees no honest git would write, exported without a file ever landing outside the target."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygit2
import pytest
from pygit2.enums import ObjectType
from radaway_core.report.errors import RepositoryUnreadableError
from radaway_core.report.repository import open_repository

if TYPE_CHECKING:
    from pathlib import Path

    from pygit2 import Oid
    from radaway_core.report.repository import Repository

AUTHOR = pygit2.Signature('test', 'test@example.com')
WHOLE_REPOSITORY = ('.',)


@dataclass(frozen=True, slots=True, kw_only=True)
class TreeRow:
    mode: str
    name: str
    content: Oid

    @property
    def raw(self) -> bytes:
        return f'{self.mode} {self.name}\0'.encode() + self.content.raw


@dataclass(frozen=True, slots=True, kw_only=True)
class TreeForge:
    root: Path
    git: pygit2.Repository

    def write_file(self, name: str) -> TreeRow:
        return TreeRow(mode='100644', name=name, content=self.git.create_blob(b'evil = 1\n'))

    def write_link(self, name: str, destination: Path) -> TreeRow:
        content = self.git.create_blob(bytes(destination))
        return TreeRow(mode='120000', name=name, content=content)

    def write_folder(self, name: str, *rows: TreeRow) -> TreeRow:
        content = self.git.write(ObjectType.TREE, b''.join(row.raw for row in rows))
        return TreeRow(mode='40000', name=name, content=content)

    def commit_rows(self, *rows: TreeRow) -> Repository:
        tree = self.write_folder('root', *rows)
        self.git.create_commit('HEAD', AUTHOR, AUTHOR, 'hostile', tree.content, [])
        return open_repository(self.root)


@pytest.fixture
def tree_forge(tmp_path: Path) -> TreeForge:
    root = tmp_path.joinpath('repository')
    return TreeForge(root=root, git=pygit2.init_repository(root))


@pytest.fixture
def export_target(tmp_path: Path) -> Path:
    target = tmp_path.joinpath('target')
    target.mkdir()
    return target


class TestContainedTrees:
    @pytest.fixture
    def outside(self, tmp_path: Path) -> Path:
        outside = tmp_path.joinpath('outside')
        outside.mkdir()
        return outside

    @pytest.fixture
    def link_under_folder(self, tree_forge: TreeForge, outside: Path) -> Repository:
        link = tree_forge.write_link('twice', outside)
        evil = tree_forge.write_file('evil.py')
        return tree_forge.commit_rows(link, tree_forge.write_folder('twice', evil))

    @pytest.fixture
    def link_under_file(self, tree_forge: TreeForge, outside: Path) -> Repository:
        link = tree_forge.write_link('twice', outside.joinpath('evil.py'))
        return tree_forge.commit_rows(link, tree_forge.write_file('twice'))

    @pytest.mark.regression
    def test_a_folder_sharing_its_name_with_a_link_stays_in_the_target(
        self, link_under_folder: Repository, export_target: Path, outside: Path
    ) -> None:
        link_under_folder.open_snapshot('HEAD', WHOLE_REPOSITORY).export(export_target)
        assert not set(outside.iterdir())
        assert export_target.joinpath('twice', 'evil.py').is_file()

    @pytest.mark.regression
    def test_a_file_sharing_its_name_with_a_link_stays_in_the_target(
        self, link_under_file: Repository, export_target: Path, outside: Path
    ) -> None:
        link_under_file.open_snapshot('HEAD', WHOLE_REPOSITORY).export(export_target)
        assert not set(outside.iterdir())
        assert export_target.joinpath('twice').is_file()


class TestRefusedTrees:
    @pytest.fixture
    def file_under_folder(self, tree_forge: TreeForge) -> Repository:
        evil = tree_forge.write_file('evil.py')
        return tree_forge.commit_rows(
            tree_forge.write_file('twice'), tree_forge.write_folder('twice', evil)
        )

    @pytest.fixture
    def climbing(self, tree_forge: TreeForge) -> Repository:
        evil = tree_forge.write_file('evil.py')
        return tree_forge.commit_rows(tree_forge.write_folder('..', evil))

    @pytest.mark.regression
    def test_a_folder_sharing_its_name_with_a_file_is_refused(
        self, file_under_folder: Repository, export_target: Path
    ) -> None:
        snapshot = file_under_folder.open_snapshot('HEAD', WHOLE_REPOSITORY)
        with pytest.raises(RepositoryUnreadableError):
            snapshot.export(export_target)

    @pytest.mark.regression
    def test_a_path_that_climbs_out_of_the_tree_is_refused(self, climbing: Repository) -> None:
        with pytest.raises(RepositoryUnreadableError):
            climbing.open_snapshot('HEAD', WHOLE_REPOSITORY)
