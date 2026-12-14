"""The thirteen pinned packages: seven that decide the verdict and six measured beside them."""

from dataclasses import dataclass
from itertools import chain
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

from radaway_history.domain import CommitRange
from radaway_study.packages import StudyPackage

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True, slots=True, kw_only=True)
class CouplingPackage:
    package: StudyPackage
    first_commit: str

    @property
    def span(self) -> CommitRange:
        return CommitRange(base=self.first_commit, tip=self.package.measured)


@dataclass(frozen=True, slots=True, kw_only=True)
class CouplingStudy:
    deciding: Sequence[CouplingPackage] = ()
    beside: Sequence[CouplingPackage] = ()

    @property
    def packages(self) -> Sequence[CouplingPackage]:
        return tuple(chain(self.deciding, self.beside))


CELERY_PACKAGE = StudyPackage(
    name='celery',
    folder=PurePosixPath('celery'),
    measured='3f2aed4b565d0d9dc4c8dc7fec6e8516a29017ba',
    counted_until='5c67264064e141411af2ed10ae7aa63d967a8d05',
    subjects_read=50,
    not_a_fix=3,
    too_vague=2,
)
CELERY = CouplingPackage(
    package=CELERY_PACKAGE, first_commit='dd5db41a55cd49f387dc9c5351ec8923b3cb1a19'
)

PYLINT_PACKAGE = StudyPackage(
    name='pylint',
    folder=PurePosixPath('pylint'),
    measured='3e9e613bf5e84c9078466c8650209079a4e8ce4b',
    counted_until='0cf049ca0afe03826f9124643bf9cb9cbdb2b341',
    subjects_read=50,
)
PYLINT = CouplingPackage(
    package=PYLINT_PACKAGE, first_commit='4becf6f9e596b45401680c4947e2d92c953d5e08'
)

SCRAPY_PACKAGE = StudyPackage(
    name='scrapy',
    folder=PurePosixPath('scrapy'),
    measured='37be9da4e4d65c90b26197b7efafde0f213e56b0',
    counted_until='d2052b866c35f036d00307b80208b47ba1f9aa6f',
    subjects_read=50,
    not_a_fix=2,
    too_vague=3,
)
SCRAPY = CouplingPackage(
    package=SCRAPY_PACKAGE, first_commit='5c13be380afe5829b456197c01a611d7f204b3a8'
)

SPHINX_PACKAGE = StudyPackage(
    name='sphinx',
    folder=PurePosixPath('sphinx'),
    measured='19dfc3f5afa31407df2c009540237bd09731a51b',
    counted_until='793bb7e01c2196250d2ac644d6cc85af3efb53b9',
    subjects_read=38,
    not_a_fix=4,
    too_vague=2,
)
SPHINX = CouplingPackage(
    package=SPHINX_PACKAGE, first_commit='6219bccc477caba671e7c4a3a92a6626b33d5006'
)

MITMPROXY_PACKAGE = StudyPackage(
    name='mitmproxy',
    folder=PurePosixPath('mitmproxy'),
    measured='18eb29c7364bb5dafab1af3e4259e70b9a5fbfc3',
    counted_until='046618526875cad96d23043bef78b3ffd422b033',
    subjects_read=36,
    not_a_fix=5,
    too_vague=1,
)
MITMPROXY = CouplingPackage(
    package=MITMPROXY_PACKAGE, first_commit='cb0e3287090786fad566feb67ac07b8ef361b2c3'
)

MATPLOTLIB_PACKAGE = StudyPackage(
    name='matplotlib',
    folder=PurePosixPath('lib/matplotlib'),
    measured='7025fb9b5d35de66a3abcd51f0e15b87950f34f2',
    counted_until='f8c028304a90dea3d20aa3dbae189cf698ae8f6b',
    subjects_read=50,
    not_a_fix=5,
)
MATPLOTLIB = CouplingPackage(
    package=MATPLOTLIB_PACKAGE, first_commit='48111d043ec52f9afb511ac447438877b236e7f3'
)

SQLALCHEMY_PACKAGE = StudyPackage(
    name='sqlalchemy',
    folder=PurePosixPath('lib/sqlalchemy'),
    measured='0683eb9b9b54f6a6f62a56a08868232328796c90',
    counted_until='a754bdfeb83e5eff76a496a9368e37bb0b749850',
    subjects_read=50,
    not_a_fix=6,
    too_vague=2,
)
SQLALCHEMY = CouplingPackage(
    package=SQLALCHEMY_PACKAGE, first_commit='ec052c6a1f1fb0236bd367c510d82f076cb67bc9'
)

SUPERAGI_PACKAGE = StudyPackage(
    name='SuperAGI',
    folder=PurePosixPath('superagi'),
    measured='0ceb9eb68be57ce227ba594f6a2190594b407f97',
    counted_until='c3c1982e7bd6a11cfed53c5a193ea502f924b1b6',
    subjects_read=47,
    not_a_fix=1,
    too_vague=9,
)
SUPERAGI = CouplingPackage(
    package=SUPERAGI_PACKAGE, first_commit='a65a557db33a2572be77dbb0bd961128f08d1788'
)

DAGSTER_PACKAGE = StudyPackage(
    name='dagster',
    folder=PurePosixPath('python_modules/dagster/dagster'),
    measured='2650a72f196b0b501e302f8a9cf54d661a9e3b1f',
    counted_until='afa38da5e107662d3b620bbb01cd3f53ba105c7e',
    subjects_read=50,
    not_a_fix=4,
)
DAGSTER = CouplingPackage(
    package=DAGSTER_PACKAGE, first_commit='7bd58d800766aad0c0501539b8f6ee3dbf74331c'
)

PREFECT_PACKAGE = StudyPackage(
    name='prefect',
    folder=PurePosixPath('src/prefect'),
    measured='1aa0186ddab86038d35cfcf9f0d2cc3d32471b03',
    counted_until='8efb12f69b0cd25cb5e06d150daf435e9861d7c1',
    subjects_read=50,
)
PREFECT = CouplingPackage(
    package=PREFECT_PACKAGE, first_commit='5d64e2da1bd11f31d16993ae1730599e13de4016'
)

CONDA_PACKAGE = StudyPackage(
    name='conda',
    folder=PurePosixPath('conda'),
    measured='cc21508563912268649f207723fd5114fa21b906',
    counted_until='ed3bde8515aee49ebfd28ef09d41c2bbcd9769f6',
    subjects_read=30,
    not_a_fix=3,
)
CONDA = CouplingPackage(
    package=CONDA_PACKAGE, first_commit='c9aea053d8619e1754b24b7283491b182a01dde8'
)

DJANGO_PACKAGE = StudyPackage(
    name='django',
    folder=PurePosixPath('django'),
    measured='3d819e23240ab6f903eb60d76237628981fd52b5',
    counted_until='fe7b7dc8b47937e6e4e7979a8b2ec1ba0fa122b2',
    subjects_read=50,
    not_a_fix=11,
    too_vague=10,
)
DJANGO = CouplingPackage(
    package=DJANGO_PACKAGE, first_commit='d6ded0e91bcdd2a8f7a221f6a5552a33fe545359'
)

TWISTED_PACKAGE = StudyPackage(
    name='twisted',
    folder=PurePosixPath('src/twisted'),
    measured='0e4ee19218e2bf02de8324e909626afb99e8829e',
    counted_until='8ea2370e8d34e71ff6765ab4739419e309230486',
    subjects_read=50,
    not_a_fix=30,
    too_vague=3,
)
TWISTED = CouplingPackage(
    package=TWISTED_PACKAGE, first_commit='81dd97482dc36f6c0871dcea1efebfc59203f709'
)

STUDY = CouplingStudy(
    deciding=(CELERY, PYLINT, SCRAPY, SPHINX, MITMPROXY, MATPLOTLIB, SQLALCHEMY),
    beside=(SUPERAGI, DAGSTER, PREFECT, CONDA, DJANGO, TWISTED),
)
