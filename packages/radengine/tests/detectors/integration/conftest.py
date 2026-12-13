"""The scratch package every detector test writes its sources into."""

from typing import TYPE_CHECKING

import pytest
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def source_tree(tmp_path: Path) -> SourceTree:
    return SourceTree(root=tmp_path)
