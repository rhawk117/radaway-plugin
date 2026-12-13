"""Paths into this repository that the plugin tests share."""

from typing import TYPE_CHECKING

import pytest

from tests.plugin.pack.paths import PackPaths

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def pack_paths(repository_root: Path) -> PackPaths:
    return PackPaths(root=repository_root)
