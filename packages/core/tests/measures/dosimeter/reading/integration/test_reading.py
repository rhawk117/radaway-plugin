"""A reading of the relational fixture: its sources, its scope, and a saved copy that reads back."""

import itertools
import operator
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.checks.selection import open_checks
from radaway_core.measures.dosimeter.scope import build_reading_scope
from radaway_core.measures.dosimeter.services import create_dosimeter, select_charged
from radaway_core.measures.dosimeter.store import load_reading, save_reading
from radaway_core.settings import Configuration, Settings
from radaway_testkit.files import write_file

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from radaway_core.measures.dosimeter.domain import Reading

SOURCE_ORDER = operator.attrgetter('file', 'line', 'kind', 'summary')


def take_reading(
    package: Path, tests: Path, *, files: Sequence[Path] = (), scanner: RuleScanner | None = None
) -> Reading:
    checks = open_checks(scanner or RuleScanner())
    dosimeter = create_dosimeter(checks, build_reading_scope((package, tests), files))
    return dosimeter.take_reading()


@pytest.fixture
def whole_reading(shop_package: Path, shop_tests: Path) -> Reading:
    return take_reading(shop_package, shop_tests)


class TestReading:
    @pytest.fixture
    def billing_only(self, shop_package: Path, shop_tests: Path) -> Reading:
        billing = shop_package.joinpath('billing.py')
        return take_reading(shop_package, shop_tests, files=(billing,))

    def test_the_weight_adds_up_to_the_charged_items(self, whole_reading: Reading) -> None:
        charged = select_charged(whole_reading.items)
        assert whole_reading.weight == sum(item.weight for item in charged)

    def test_the_tallies_add_up_to_the_weight(self, whole_reading: Reading) -> None:
        assert sum(whole_reading.by_kind.values()) == whole_reading.weight
        assert sum(whole_reading.by_principle.values()) == whole_reading.weight

    def test_every_finding_is_kept_as_an_item(self, whole_reading: Reading) -> None:
        assert whole_reading.findings == len(whole_reading.items)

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


class TestWhatCounts:
    code = 'LIMIT = 3\n\n\ndef read_total(x):\n    return x + LIMIT\n'
    test_code = 'def test_total():\n    assert all([True])\n'
    exports = "from pkg.totals import read_total\n\n__all__ = ('read_total',)\n"

    @pytest.fixture
    def package(self, tmp_path: Path) -> Path:
        package = tmp_path.joinpath('pkg')
        write_file(package.joinpath('totals.py'), self.code)
        return package

    @pytest.fixture
    def tests(self, tmp_path: Path) -> Path:
        tests = tmp_path.joinpath('tests')
        write_file(tests.joinpath('test_totals.py'), self.test_code)
        return tests

    @pytest.fixture
    def bare(self, package: Path, tests: Path) -> Reading:
        return take_reading(package, tests)

    @pytest.mark.regression
    def test_a_rule_hit_in_a_test_counts(self, bare: Reading) -> None:
        assert 'test-assert-all' in {item.kind for item in bare.items}

    @pytest.mark.regression
    def test_an_export_file_leaves_the_dose_alone(
        self, bare: Reading, package: Path, tests: Path
    ) -> None:
        write_file(package.joinpath('__init__.py'), self.exports)
        assert take_reading(package, tests).dose == bare.dose

    def test_export_files_alone_still_have_lines(self, tmp_path: Path) -> None:
        package = tmp_path.joinpath('only')
        write_file(package.joinpath('__init__.py'), self.exports)
        assert take_reading(package, tmp_path.joinpath('none')).code_lines == 2

    def test_tests_inside_the_package_are_read_once(self, package: Path, tmp_path: Path) -> None:
        nested = package.joinpath('tests')
        write_file(nested.joinpath('test_totals.py'), self.test_code)
        assert take_reading(package, nested) == take_reading(package, tmp_path.joinpath('none'))


class TestFoldersWithOneName:
    copying = 'field-by-field-copy'
    copier = (
        'def copy_order(order):\n'
        '    return Order(name=order.name, price=order.price, count=order.count)\n'
    )

    @pytest.fixture
    def first(self, tmp_path: Path) -> Path:
        first = tmp_path.joinpath('first', 'shop')
        write_file(first.joinpath('orders.py'), 'total_price = 1\n')
        return first

    @pytest.fixture
    def second(self, tmp_path: Path) -> Path:
        second = tmp_path.joinpath('second', 'shop')
        write_file(second.joinpath('orders.py'), self.copier)
        return second

    @pytest.mark.regression
    def test_a_finding_names_the_file_it_was_found_in(self, first: Path, second: Path) -> None:
        reading = take_reading(first, second)
        copied = {item.file for item in reading.items if item.kind == self.copying}
        assert copied == {str(second.joinpath('orders.py').resolve())}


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
        settings = Settings(exclude=('shop/billing.py',))
        configuration = Configuration(root=root.resolve(), settings=settings)
        scanner = RuleScanner(configuration=configuration)
        return take_reading(shop_package, shop_tests, scanner=scanner)

    def test_an_excluded_file_adds_neither_findings_nor_lines(
        self, without_billing: Reading, whole_reading: Reading
    ) -> None:
        named = {PurePosixPath(item.file).name for item in without_billing.items}
        assert 'billing.py' not in named
        assert without_billing.code_lines < whole_reading.code_lines
