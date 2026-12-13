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
from radaway_testkit.files import write_file

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_dosimeter.domain import Reading

SOURCE_ORDER = operator.attrgetter('file', 'line', 'kind', 'summary')


def take_reading(
    package: Path, tests: Path, *, files: Sequence[Path] = (), scanner: RuleScanner | None = None
) -> Reading:
    scope = build_reading_scope(packages=(package,), tests=(tests,), files=files)
    dosimeter = create_dosimeter(
        scanner=scanner or RuleScanner(), scope=scope, packages=resolve_paths((package,))
    )
    return dosimeter.take_reading()


@pytest.fixture
def whole_reading(shop_package: Path, shop_tests: Path) -> Reading:
    return take_reading(shop_package, shop_tests)


class TestReading:
    @pytest.fixture
    def billing_only(self, shop_package: Path, shop_tests: Path) -> Reading:
        billing = shop_package.joinpath('billing.py')
        return take_reading(shop_package, shop_tests, files=(billing,))

    def test_the_weight_adds_up_to_the_items(self, whole_reading: Reading) -> None:
        assert whole_reading.weight == sum(item.weight for item in whole_reading.items)

    def test_items_are_ordered_by_place(self, whole_reading: Reading) -> None:
        backwards = {
            (first, second)
            for first, second in itertools.pairwise(whole_reading.items)
            if SOURCE_ORDER(first) > SOURCE_ORDER(second)
        }
        assert not backwards

    def test_a_narrowed_scope_counts_only_its_file(self, billing_only: Reading) -> None:
        assert {PurePosixPath(item.file).name for item in billing_only.items} <= {'billing.py'}

    def test_a_narrowed_scope_records_what_it_counted(self, billing_only: Reading) -> None:
        [counted] = billing_only.scope
        assert PurePosixPath(counted).name == 'billing.py'

    def test_a_saved_reading_reads_back_unchanged(
        self, whole_reading: Reading, tmp_path: Path
    ) -> None:
        target = tmp_path.joinpath('reading.json')
        save_reading(whole_reading, target)
        assert load_reading(target) == whole_reading


class TestUnreadablePaths:
    @pytest.fixture
    def package(self, tmp_path: Path) -> Path:
        package = tmp_path.joinpath('pkg')
        write_file(package.joinpath('totals.py'), 'total_price = 1\n')
        package.joinpath('folder.py').mkdir()
        package.joinpath('dangling.py').symlink_to('gone.py')
        return package

    @pytest.mark.regression
    def test_a_dangling_link_or_a_folder_is_not_read(self, package: Path, tmp_path: Path) -> None:
        tests = tmp_path.joinpath('tests')
        assert take_reading(package, tests).code_lines == 1


class TestExcludedFiles:
    @pytest.fixture
    def without_billing(self, shop_package: Path, shop_tests: Path) -> Reading:
        root = shop_package.parent
        settings = Settings(exclude=['shop/billing.py'])
        configuration = Configuration(root=root.resolve(), settings=settings)
        scanner = RuleScanner(configuration=configuration)
        return take_reading(shop_package, shop_tests, scanner=scanner)

    def test_an_excluded_file_adds_neither_findings_nor_lines(
        self, without_billing: Reading, whole_reading: Reading
    ) -> None:
        named = {PurePosixPath(item.file).name for item in without_billing.items}
        assert 'billing.py' not in named
        assert without_billing.code_lines < whole_reading.code_lines
