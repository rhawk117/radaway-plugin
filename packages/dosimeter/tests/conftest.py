"""The relational fixture, the package every dosimeter integration test reads."""

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture
def shop_package(repository_root: Path) -> Path:
    return repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack', 'relational', 'shop')


@pytest.fixture
def shop_tests(repository_root: Path) -> Path:
    return repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack', 'relational', 'tests')
