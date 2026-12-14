import tomllib
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path


@pytest.fixture(scope='session')
def mdformat_options(repository_root: Path) -> dict[str, object]:
    options = tomllib.loads(repository_root.joinpath('.mdformat.toml').read_text(encoding='utf-8'))
    options.pop('exclude')
    return options
