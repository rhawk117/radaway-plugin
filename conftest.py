import os
import tomllib
from pathlib import Path

import mdformat
import pytest
from hypothesis import settings
from radaway_testkit.repositories import ScratchRepository


def resolve_hypothesis_profile() -> str:
    default_value = 'ci' if os.getenv('CI') == 'true' else 'dev'
    return os.getenv('HYPOTHESIS_PROFILE', default_value)


settings.register_profile('dev', max_examples=50, print_blob=True)
settings.register_profile('ci', parent=settings.get_profile('ci'), max_examples=300)
settings.register_profile('thorough', parent=settings.get_profile('ci'), max_examples=1000)
settings.load_profile(resolve_hypothesis_profile())

TESTS_DIRECTORY = 'tests'
TIER_NAMES = frozenset({'unit', 'integration', 'smoke', 'e2e'})
SHORTEST_TIERED_PATH = 3


def find_tests_root(path: Path) -> Path | None:
    return next((parent for parent in path.parents if parent.name == TESTS_DIRECTORY), None)


def read_tier(path: Path) -> str:
    tests_root = find_tests_root(path)
    if not tests_root or len(path.relative_to(tests_root).parts) < SHORTEST_TIERED_PATH:
        return ''

    folder = path.parent.name
    return folder if folder in TIER_NAMES else ''


def is_test_module(config: pytest.Config, file_path: Path) -> bool:
    patterns = map(str, config.getini('python_files'))
    return any(map(file_path.match, patterns))


def pytest_collect_file(file_path: Path, parent: pytest.Collector) -> None:
    if not is_test_module(parent.config, file_path):
        return

    if not find_tests_root(file_path) or read_tier(file_path):
        return

    tiers = ', '.join(sorted(TIER_NAMES))
    message = (
        f'{file_path} is not under tests/<concept>/<tier>/, '
        f'where the tier is one of the directories {tiers}'
    )
    raise pytest.UsageError(message)


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    tiered = (item for item in items if read_tier(item.path))
    for item in tiered:
        item.add_marker(read_tier(item.path))


@pytest.fixture
def isolated_workdir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture(scope='session')
def repository_root() -> Path:
    return Path(__file__).parent.resolve()


@pytest.fixture(scope='session')
def pack_fixtures(repository_root: Path) -> Path:
    return repository_root.joinpath('harness', 'testkit', 'fixtures', 'pack')


@pytest.fixture(scope='session')
def shop_package(pack_fixtures: Path) -> Path:
    return pack_fixtures.joinpath('relational', 'shop')


@pytest.fixture(scope='session')
def shop_tests(pack_fixtures: Path) -> Path:
    return pack_fixtures.joinpath('relational', 'tests')


@pytest.fixture
def scratch_repository(tmp_path: Path) -> ScratchRepository:
    return ScratchRepository(root=tmp_path)


@pytest.fixture(scope='session')
def mdformat_options(repository_root: Path) -> dict[str, object]:
    text = repository_root.joinpath('.mdformat.toml').read_text(encoding='utf-8')
    options = dict[str, object](tomllib.loads(text))
    options.pop('exclude')
    mdformat.text('warm up\n', options=options)
    return options
