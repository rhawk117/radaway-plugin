"""A constant is shared only when one definition is imported by many modules."""

import contextlib
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from radaway_core.checks.detectors.domain import Limits
from radaway_core.checks.detectors.envy import ConstantDependencies
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from collections.abc import Generator, Mapping

    from radaway_core.checks.detectors.domain import Detector

LIMIT = Limits().constant_importers
SHARED_MARK = 'is imported by'
DEFINITION = 'STUDY = 1\n'
ABSOLUTE_IMPORT = 'from pkg.home import STUDY\n'
RELATIVE_IMPORT = 'from .home import STUDY\n'
RELATIVE_USERS = 2
PACKAGE_IMPORT = 'from pkg import STUDY\n'
REEXPORT = 'from .home import STUDY\n'
ALIASED_REEXPORT = 'from .home import STUDY as ALIAS\n'
ALIAS_IMPORT = 'from pkg import ALIAS\n'
IMPORT_THEN_ASSIGN = 'from pkg.base import STUDY\nSTUDY = 2\n'


@contextlib.contextmanager
def open_tree() -> Generator[SourceTree]:
    with tempfile.TemporaryDirectory() as folder:
        yield SourceTree(root=Path(folder))


def import_home(prefix: str, statement: str, count: int) -> dict[str, str]:
    return {f'pkg/{prefix}{index}.py': statement for index in range(count)}


@dataclass(frozen=True, slots=True, kw_only=True)
class SharedFinder:
    detector: Detector

    def find(self, files: Mapping[str, str]) -> set[str]:
        with open_tree() as tree:
            corpus = tree.load(files)
            found = self.detector.find_problems(corpus)
            return {finding.summary for finding in found if SHARED_MARK in finding.summary}


@pytest.fixture(scope='module')
def constant_detector() -> Detector:
    return ConstantDependencies(limits=Limits())


@pytest.fixture(scope='module')
def shared_finder(constant_detector: Detector) -> SharedFinder:
    return SharedFinder(detector=constant_detector)


class TestDistinctConstants:
    @pytest.fixture
    def separate_definitions(self) -> dict[str, str]:
        homes = {f'pkg/home{index}.py': DEFINITION for index in range(LIMIT)}
        users = {
            f'pkg/user{index}.py': f'from pkg.home{index} import STUDY\n' for index in range(LIMIT)
        }
        return {**homes, **users}

    @pytest.fixture
    def assigned_after_import(self) -> dict[str, str]:
        users = import_home('user', ABSOLUTE_IMPORT, LIMIT)
        return {'pkg/base.py': DEFINITION, 'pkg/home.py': IMPORT_THEN_ASSIGN, **users}

    @pytest.mark.regression
    def test_same_named_constants_of_different_modules_are_not_counted_together(
        self, shared_finder: SharedFinder, separate_definitions: dict[str, str]
    ) -> None:
        assert not shared_finder.find(separate_definitions)

    @pytest.mark.regression
    def test_a_module_that_assigns_the_name_is_its_own_home(
        self, shared_finder: SharedFinder, assigned_after_import: dict[str, str]
    ) -> None:
        found = shared_finder.find(assigned_after_import)
        assert found == {f'STUDY is imported by {LIMIT} modules'}


class TestOneConstant:
    @pytest.fixture
    def one_definition(self) -> dict[str, str]:
        users = import_home('user', ABSOLUTE_IMPORT, LIMIT)
        return {'pkg/home.py': DEFINITION, **users}

    @pytest.fixture
    def definition_imported_both_ways(self) -> dict[str, str]:
        relative = import_home('near', RELATIVE_IMPORT, RELATIVE_USERS)
        absolute = import_home('far', ABSOLUTE_IMPORT, LIMIT)
        return {'pkg/home.py': DEFINITION, **relative, **absolute}

    def test_one_constant_imported_by_enough_modules_is_shared(
        self, shared_finder: SharedFinder, one_definition: dict[str, str]
    ) -> None:
        found = shared_finder.find(one_definition)
        assert f'STUDY is imported by {LIMIT} modules' in found

    def test_a_constant_imported_both_ways_is_counted_once_per_definition(
        self, shared_finder: SharedFinder, definition_imported_both_ways: dict[str, str]
    ) -> None:
        found = shared_finder.find(definition_imported_both_ways)
        assert f'STUDY is imported by {LIMIT + RELATIVE_USERS} modules' in found


class TestReexportedConstants:
    @pytest.fixture
    def reexported_definition(self) -> dict[str, str]:
        through_package = import_home('via', PACKAGE_IMPORT, LIMIT - 1)
        direct = import_home('direct', ABSOLUTE_IMPORT, 1)
        return {'pkg/__init__.py': REEXPORT, 'pkg/home.py': DEFINITION, **through_package, **direct}

    @pytest.fixture
    def aliased_reexport(self) -> dict[str, str]:
        through_alias = import_home('via', ALIAS_IMPORT, LIMIT)
        direct = import_home('direct', ABSOLUTE_IMPORT, 1)
        return {
            'pkg/__init__.py': ALIASED_REEXPORT,
            'pkg/home.py': DEFINITION,
            **through_alias,
            **direct,
        }

    @pytest.mark.regression
    def test_a_constant_reached_through_a_reexport_is_counted_once(
        self, shared_finder: SharedFinder, reexported_definition: dict[str, str]
    ) -> None:
        found = shared_finder.find(reexported_definition)
        assert f'STUDY is imported by {LIMIT + 1} modules' in found

    @pytest.mark.regression
    def test_an_aliased_reexport_is_counted_with_its_original_constant(
        self, shared_finder: SharedFinder, aliased_reexport: dict[str, str]
    ) -> None:
        found = shared_finder.find(aliased_reexport)
        assert f'STUDY is imported by {LIMIT + 2} modules' in found
