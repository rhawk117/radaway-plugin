"""An empty git repository for a test to fill."""

from typing import TYPE_CHECKING

import pytest
from radaway_testkit.repositories import ScratchRepository

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def scratch_repository(tmp_path: Path) -> ScratchRepository:
    return ScratchRepository(root=tmp_path)
