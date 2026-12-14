"""The step every experiment shares: keep the rows of a run and observe each one."""

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from radaway_study.results import RunSamples, Sample

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.files import PackageFacts
    from radaway_study.packages import StudyPackage
    from radaway_study.results import Observation


@runtime_checkable
class Run[Row](Protocol):
    @property
    def label(self) -> str: ...

    def keeps(self, row: Row) -> bool: ...

    def observe(self, row: Row) -> Observation: ...


@runtime_checkable
class PackageRows[Row](Protocol):
    @property
    def facts(self) -> PackageFacts: ...

    @property
    def rows(self) -> Sequence[Row]: ...


def sample_rows[Row](run: Run[Row], package: StudyPackage, rows: Sequence[Row]) -> Sample:
    kept = filter(run.keeps, rows)
    observations = tuple(map(run.observe, kept))
    return Sample(package=package, observations=observations)


def sample_package[Row](run: Run[Row], package_rows: PackageRows[Row]) -> Sample:
    return sample_rows(run, package_rows.facts.package, package_rows.rows)


def build_run_samples[Row](
    run: Run[Row],
    deciding: Sequence[PackageRows[Row]],
    beside: Sequence[PackageRows[Row]],
) -> RunSamples:
    sampled = tuple(sample_package(run, package_rows) for package_rows in deciding)
    sampled_beside = tuple(sample_package(run, package_rows) for package_rows in beside)
    return RunSamples(label=run.label, deciding=sampled, beside=sampled_beside)
