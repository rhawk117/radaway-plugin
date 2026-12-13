"""The plugin's version is the same in its manifest, its project file and every member."""

import itertools
from typing import TYPE_CHECKING

import msgspec
import pytest

if TYPE_CHECKING:
    from pathlib import Path

MEMBER_FILES = ('packages/*/pyproject.toml', 'harness/*/pyproject.toml')


class Versioned(msgspec.Struct, frozen=True, kw_only=True):
    version: str


class ProjectFile(msgspec.Struct, frozen=True, kw_only=True):
    project: Versioned


def read_project_version(path: Path) -> str:
    return msgspec.toml.decode(path.read_bytes(), type=ProjectFile).project.version


class TestPluginVersion:
    @pytest.fixture
    def manifest_version(self, repository_root: Path) -> str:
        manifest = repository_root.joinpath('.claude-plugin', 'plugin.json')
        return msgspec.json.decode(manifest.read_bytes(), type=Versioned).version

    @pytest.fixture
    def member_versions(self, repository_root: Path) -> dict[str, str]:
        members = itertools.chain.from_iterable(map(repository_root.glob, MEMBER_FILES))
        return {path.parent.name: read_project_version(path) for path in members}

    def test_the_manifest_names_the_project_version(
        self, repository_root: Path, manifest_version: str
    ) -> None:
        assert read_project_version(repository_root.joinpath('pyproject.toml')) == manifest_version

    def test_every_member_is_released_at_the_plugin_version(
        self, manifest_version: str, member_versions: dict[str, str]
    ) -> None:
        assert set(member_versions.values()) == {manifest_version}
