"""The study packages are the data table of the README."""

import re
from pathlib import Path, PurePosixPath

import pytest
from radaway_placement.study import STUDY
from radaway_study.packages import StudyPackage

DATA_ROW = re.compile(
    r'^\| (\S+) \| (\S+) \| ([0-9a-f]{40})[^|]*\| ([0-9a-f]{40})[^|]*'
    r'\| (\d+) \| (\d+) \| (\d+) \|$',
    re.MULTILINE,
)


def read_readme_packages() -> dict[str, StudyPackage]:
    readme = Path(__file__).parents[3].joinpath('README.md').read_text()
    rows = DATA_ROW.findall(readme)
    return {
        name: StudyPackage(
            name=name,
            folder=PurePosixPath(folder),
            measured=measured,
            counted_until=counted_until,
            subjects_read=int(subjects_read),
            not_a_fix=int(not_a_fix),
            too_vague=int(too_vague),
        )
        for name, folder, measured, counted_until, subjects_read, not_a_fix, too_vague in rows
    }


class TestStudyPackages:
    @pytest.mark.regression
    def test_the_packages_are_the_readme_data_table(self) -> None:
        assert read_readme_packages() == {package.name: package for package in STUDY.packages}
