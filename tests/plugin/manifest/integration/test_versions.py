"""The plugin's version is the same in its manifest, its project file and every package."""

import json
import tomllib
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path


def read_project_version(path: Path) -> str:
    return tomllib.loads(path.read_text(encoding='utf-8'))['project']['version']


class TestPluginVersion:
    @pytest.fixture
    def manifest_version(self, repository_root: Path) -> str:
        manifest = repository_root.joinpath('.claude-plugin', 'plugin.json')
        return json.loads(manifest.read_text(encoding='utf-8'))['version']

    @pytest.fixture
    def project_version(self, repository_root: Path) -> str:
        return read_project_version(repository_root.joinpath('pyproject.toml'))

    @pytest.fixture
    def package_versions(self, repository_root: Path) -> dict[str, str]:
        projects = sorted(repository_root.joinpath('packages').glob('*/pyproject.toml'))
        return {project.parent.name: read_project_version(project) for project in projects}

    def test_manifest_and_project_file_name_the_same_version(
        self, manifest_version: str, project_version: str
    ) -> None:
        assert manifest_version == project_version

    def test_every_package_is_released_at_the_plugin_version(
        self, manifest_version: str, package_versions: dict[str, str]
    ) -> None:
        assert set(package_versions.values()) == {manifest_version}
