"""The thirteen pinned packages: seven that decide the verdict and six measured beside them."""

from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING

from radaway_core.measures.history.domain import CommitRange

from radaway_study import pinned

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.packages import StudyPackage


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


CELERY = CouplingPackage(
    package=pinned.CELERY, first_commit='dd5db41a55cd49f387dc9c5351ec8923b3cb1a19'
)

PYLINT = CouplingPackage(
    package=pinned.PYLINT, first_commit='4becf6f9e596b45401680c4947e2d92c953d5e08'
)

SCRAPY = CouplingPackage(
    package=pinned.SCRAPY, first_commit='5c13be380afe5829b456197c01a611d7f204b3a8'
)

SPHINX = CouplingPackage(
    package=pinned.SPHINX, first_commit='6219bccc477caba671e7c4a3a92a6626b33d5006'
)

MITMPROXY = CouplingPackage(
    package=pinned.MITMPROXY, first_commit='cb0e3287090786fad566feb67ac07b8ef361b2c3'
)

MATPLOTLIB = CouplingPackage(
    package=pinned.MATPLOTLIB, first_commit='48111d043ec52f9afb511ac447438877b236e7f3'
)

SQLALCHEMY = CouplingPackage(
    package=pinned.SQLALCHEMY, first_commit='ec052c6a1f1fb0236bd367c510d82f076cb67bc9'
)

SUPERAGI = CouplingPackage(
    package=pinned.SUPERAGI, first_commit='a65a557db33a2572be77dbb0bd961128f08d1788'
)

DAGSTER = CouplingPackage(
    package=pinned.DAGSTER, first_commit='7bd58d800766aad0c0501539b8f6ee3dbf74331c'
)

PREFECT = CouplingPackage(
    package=pinned.PREFECT, first_commit='5d64e2da1bd11f31d16993ae1730599e13de4016'
)

CONDA = CouplingPackage(
    package=pinned.CONDA, first_commit='c9aea053d8619e1754b24b7283491b182a01dde8'
)

DJANGO = CouplingPackage(
    package=pinned.DJANGO, first_commit='d6ded0e91bcdd2a8f7a221f6a5552a33fe545359'
)

TWISTED = CouplingPackage(
    package=pinned.TWISTED, first_commit='81dd97482dc36f6c0871dcea1efebfc59203f709'
)

STUDY = CouplingStudy(
    deciding=(CELERY, PYLINT, SCRAPY, SPHINX, MITMPROXY, MATPLOTLIB, SQLALCHEMY),
    beside=(SUPERAGI, DAGSTER, PREFECT, CONDA, DJANGO, TWISTED),
)
