"""A constant is shared only when one definition is imported by many modules."""

import contextlib
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from radaway_radengine.detectors.domain import Limits
from radaway_radengine.detectors.envy import ConstantDependencies
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping

    from radaway_radengine.detectors.domain import Detector

LIMIT = Limits().constant_importers
SHARED_MARK = 'is imported by'
DEFINITION = 'STUDY = 1\n'
ABSOLUTE_IMPORT = 'from pkg.home import STUDY\n'
RELATIVE_IMPORT = 'from .home import STUDY\n'
RELATIVE_USERS = 2
PACKAGE_IMPORT = 'from pkg import STUDY\n'
REEXPORT = 'from .home import STUDY\n'


@pytest.fixture(scope='module')
def constant_detector() -> Detector:
    return ConstantDependencies(limits=Limits())


@contextlib.contextmanager
def open_tree() -> Generator[SourceTree]:
    with tempfile.TemporaryDirectory() as folder:
        yield SourceTree(root=Path(folder))


def import_home(prefix: str, statement: str, count: int) -> dict[str, str]:
    return {f'pkg/{prefix}{index}.py': statement for index in range(count)}


class TestSharedConstants:
    @pytest.fixture
    def separate_definitions(self) -> dict[str, str]:
        homes = {f'pkg/home{index}.py': DEFINITION for index in range(LIMIT)}
        users = {
            f'pkg/user{index}.py': f'from pkg.home{index} import STUDY\n' for index in range(LIMIT)
        }
        return {**homes, **users}

    @pytest.fixture
    def one_definition(self) -> dict[str, str]:
        users = import_home('user', ABSOLUTE_IMPORT, LIMIT)
        return {'pkg/home.py': DEFINITION, **users}

    @pytest.fixture
    def definition_imported_both_ways(self) -> dict[str, str]:
        relative = import_home('near', RELATIVE_IMPORT, RELATIVE_USERS)
        absolute = import_home('far', ABSOLUTE_IMPORT, LIMIT)
        return {'pkg/home.py': DEFINITION, **relative, **absolute}

    @pytest.fixture
    def reexported_definition(self) -> dict[str, str]:
        through_package = import_home('via', PACKAGE_IMPORT, LIMIT - 1)
        direct = import_home('direct', ABSOLUTE_IMPORT, 1)
        return {'pkg/__init__.py': REEXPORT, 'pkg/home.py': DEFINITION, **through_package, **direct}

    def find_shared(self, detector: Detector, files: Mapping[str, str]) -> set[str]:
        with open_tree() as tree:
            corpus = tree.load(files)
            found = detector.find_problems(corpus)
            return {finding.summary for finding in found if SHARED_MARK in finding.summary}

    @pytest.mark.regression
    def test_same_named_constants_of_different_modules_are_not_counted_together(
        self, constant_detector: Detector, separate_definitions: dict[str, str]
    ) -> None:
        assert not self.find_shared(constant_detector, separate_definitions)

    @pytest.mark.regression
    def test_a_constant_reached_through_a_reexport_is_counted_once(
        self, constant_detector: Detector, reexported_definition: dict[str, str]
    ) -> None:
        found = self.find_shared(constant_detector, reexported_definition)
        assert f'STUDY is imported by {LIMIT + 1} modules' in found

    def test_one_constant_imported_by_enough_modules_is_shared(
        self, constant_detector: Detector, one_definition: dict[str, str]
    ) -> None:
        found = self.find_shared(constant_detector, one_definition)
        assert f'STUDY is imported by {LIMIT} modules' in found

    def test_a_constant_imported_both_ways_is_counted_once_per_definition(
        self, constant_detector: Detector, definition_imported_both_ways: dict[str, str]
    ) -> None:
        found = self.find_shared(constant_detector, definition_imported_both_ways)
        assert f'STUDY is imported by {LIMIT + RELATIVE_USERS} modules' in found
