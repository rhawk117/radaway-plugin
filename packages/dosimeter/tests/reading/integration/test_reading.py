"""A reading of the relational fixture: its sources, its scope, and a saved copy that reads back."""

import itertools
import operator
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from radaway_astgrep import RuleScanner
from radaway_core.settings import Configuration, Settings
from radaway_dosimeter.scope import build_reading_scope, resolve_paths
from radaway_dosimeter.services import create_dosimeter
from radaway_dosimeter.store import load_reading, save_reading

if TYPE_CHECKING:
    from pathlib import Path

    from radaway_dosimeter.domain import Reading

SOURCE_ORDER = operator.attrgetter('file', 'line', 'kind', 'summary')


def take_reading(shop: Path, shop_tests: Path, files: list[Path]) -> Reading:
    scope = build_reading_scope(packages=[shop], tests=[shop_tests], files=files)
    dosimeter = create_dosimeter(scanner=RuleScanner(), scope=scope, packages=resolve_paths([shop]))
    return dosimeter.take_reading()


class TestReading:
    @pytest.fixture
    def whole(self, shop: Path, shop_tests: Path) -> Reading:
        return take_reading(shop, shop_tests, [])

    @pytest.fixture
    def billing_only(self, shop: Path, shop_tests: Path) -> Reading:
        return take_reading(shop, shop_tests, [shop.joinpath('billing.py')])

    def test_the_weight_adds_up_to_the_items(self, whole: Reading) -> None:
        assert whole.weight == sum(item.weight for item in whole.items)

    def test_items_are_ordered_by_place(self, whole: Reading) -> None:
        backwards = {
            (first, second)
            for first, second in itertools.pairwise(whole.items)
            if SOURCE_ORDER(first) > SOURCE_ORDER(second)
        }
        assert not backwards

    def test_a_narrowed_scope_counts_only_its_file(self, billing_only: Reading) -> None:
        assert {PurePosixPath(item.file).name for item in billing_only.items} <= {'billing.py'}

    def test_a_narrowed_scope_records_what_it_counted(self, billing_only: Reading) -> None:
        [counted] = billing_only.scope
        assert PurePosixPath(counted).name == 'billing.py'

    def test_a_saved_reading_reads_back_unchanged(self, whole: Reading, tmp_path: Path) -> None:
        target = tmp_path.joinpath('reading.json')
        save_reading(whole, target)
        assert load_reading(target) == whole


class TestExcludedFiles:
    def test_an_excluded_file_adds_neither_findings_nor_lines(
        self, shop: Path, shop_tests: Path
    ) -> None:
        scope = build_reading_scope(packages=[shop], tests=[shop_tests], files=[])
        root = shop.parent
        settings = Settings(exclude=['shop/billing.py'])
        configuration = Configuration(root=root.resolve(), settings=settings)
        excluding = create_dosimeter(
            scanner=RuleScanner(configuration=configuration),
            scope=scope,
            packages=resolve_paths([shop]),
        )
        reading = excluding.take_reading()
        whole = take_reading(shop, shop_tests, [])
        named = {PurePosixPath(item.file).name for item in reading.items}
        assert 'billing.py' not in named
        assert reading.code_lines < whole.code_lines
