"""The four study packages, each with its measured commit and the commit it is counted until."""

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyPackage:
    name: str
    folder: PurePosixPath
    measured: str
    counted_until: str
    subjects_read: int = 0
    not_a_fix: int = 0
    too_vague: int = 0


@dataclass(frozen=True, slots=True, kw_only=True)
class Study:
    listed: StudyPackage
    others: Sequence[StudyPackage] = ()

    @property
    def packages(self) -> Sequence[StudyPackage]:
        return (self.listed, *self.others)


SUPERAGI = StudyPackage(
    name='SuperAGI',
    folder=PurePosixPath('superagi'),
    measured='0ceb9eb68be57ce227ba594f6a2190594b407f97',
    counted_until='c3c1982e7bd6a11cfed53c5a193ea502f924b1b6',
    subjects_read=47,
    not_a_fix=1,
    too_vague=9,
)

DAGSTER = StudyPackage(
    name='dagster',
    folder=PurePosixPath('python_modules/dagster/dagster'),
    measured='2650a72f196b0b501e302f8a9cf54d661a9e3b1f',
    counted_until='afa38da5e107662d3b620bbb01cd3f53ba105c7e',
    subjects_read=50,
    not_a_fix=4,
)

PREFECT = StudyPackage(
    name='prefect',
    folder=PurePosixPath('src/prefect'),
    measured='1aa0186ddab86038d35cfcf9f0d2cc3d32471b03',
    counted_until='8efb12f69b0cd25cb5e06d150daf435e9861d7c1',
    subjects_read=50,
)

CONDA = StudyPackage(
    name='conda',
    folder=PurePosixPath('conda'),
    measured='cc21508563912268649f207723fd5114fa21b906',
    counted_until='ed3bde8515aee49ebfd28ef09d41c2bbcd9769f6',
    subjects_read=30,
    not_a_fix=3,
)

STUDY = Study(listed=SUPERAGI, others=(DAGSTER, PREFECT, CONDA))
