"""The study packages are the data table of the README, and seven of them decide."""

import re
from pathlib import Path, PurePosixPath

import pytest
from radaway_study.hidden_coupling.study import STUDY, CouplingPackage
from radaway_study.packages import StudyPackage

DATA_ROW = re.compile(
    r'^\| (?P<name>\S+) \| (?P<folder>\S+) \| (?P<first>[0-9a-f]{40}) '
    r'\| (?P<measured>[0-9a-f]{40})[^|]*\| (?P<counted_until>[0-9a-f]{40})[^|]*'
    r'\| (?P<subjects_read>\d+) \| (?P<not_a_fix>\d+) \| (?P<too_vague>\d+) \|$',
    re.MULTILINE,
)
DECIDING = frozenset({
    'celery',
    'pylint',
    'scrapy',
    'sphinx',
    'mitmproxy',
    'matplotlib',
    'sqlalchemy',
})
BESIDE = frozenset({'SuperAGI', 'dagster', 'prefect', 'conda', 'django', 'twisted'})


def build_package(row: re.Match[str]) -> CouplingPackage:
    fields = row.groupdict()
    package = StudyPackage(
        name=fields['name'],
        folder=PurePosixPath(fields['folder']),
        measured=fields['measured'],
        counted_until=fields['counted_until'],
        subjects_read=int(fields['subjects_read']),
        not_a_fix=int(fields['not_a_fix']),
        too_vague=int(fields['too_vague']),
    )
    return CouplingPackage(package=package, first_commit=fields['first'])


def read_readme_packages() -> dict[str, CouplingPackage]:
    readme = Path(__file__).parents[4].joinpath('hidden-coupling', 'README.md').read_text()
    packages = map(build_package, DATA_ROW.finditer(readme))
    return {package.package.name: package for package in packages}


class TestStudyPackages:
    @pytest.mark.regression
    def test_the_packages_are_the_readme_data_table(self) -> None:
        packages = {package.package.name: package for package in STUDY.packages}

        assert read_readme_packages() == packages

    def test_the_seven_approved_packages_decide(self) -> None:
        names = {package.package.name for package in STUDY.deciding}

        assert names == DECIDING

    def test_the_other_six_are_measured_beside_them(self) -> None:
        names = {package.package.name for package in STUDY.beside}

        assert names == BESIDE

    def test_the_packages_follow_the_readme_order(self) -> None:
        listed = {package.package.name: place for place, package in enumerate(STUDY.packages)}
        readme = {name: place for place, name in enumerate(read_readme_packages())}

        assert listed == readme
