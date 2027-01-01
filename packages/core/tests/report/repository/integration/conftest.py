"""The scratch repository of a test, opened the way a report command opens it."""

from typing import TYPE_CHECKING

import pytest
from radaway_core.report.repository import open_repository

if TYPE_CHECKING:
    from radaway_core.report.repository import Repository
    from radaway_testkit.repositories import ScratchRepository


@pytest.fixture
def opened_repository(changed_repository: ScratchRepository) -> Repository:
    return open_repository(changed_repository.root)
