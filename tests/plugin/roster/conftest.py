"""The roster hook of this repository."""

from typing import TYPE_CHECKING

import pytest

from tests.plugin.roster.hook import RosterHook, load_answerer

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture(scope='session')
def roster_hook(repository_root: Path) -> RosterHook:
    return RosterHook(root=repository_root, answer=load_answerer(repository_root))
