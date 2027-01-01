"""The runs of the test burden study: every formula on every package, credited once."""

from dataclasses import dataclass
from itertools import chain
from typing import TYPE_CHECKING

from radaway_core.source.files import find_python_files

from radaway_study.store import unpack_package
from radaway_study.test_burden.blame import check_source_path
from radaway_study.test_burden.credits import list_fix_credits
from radaway_study.test_burden.functions import measure_source
from radaway_study.test_burden.scores import (
    ScoreOptions,
    list_credited,
    merge_packages,
    score_package,
    score_placebo,
)
from radaway_study.test_burden.study import STUDY
from radaway_study.test_burden.verdict import VerdictPolicy

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path, PurePosixPath

    from radaway_study.packages import StudyPackage
    from radaway_study.scores import Combined, Estimate
    from radaway_study.test_burden.credits import FixCredit
    from radaway_study.test_burden.functions import FunctionMeasure
    from radaway_study.test_burden.scores import Value
    from radaway_study.test_burden.study import BurdenStudy
    from radaway_study.test_burden.verdict import Verdict

FORMULAS: tuple[Value, ...] = ('inputs', 'parameters', 'self_fields', 'burden_bits', 'seams')
HEADLINE: Value = 'inputs'
HALF_SHARE = 0.5


@dataclass(frozen=True, slots=True, kw_only=True)
class Run:
    value: Value
    min_share: float = 0.0

    @property
    def is_headline(self) -> bool:
        return self.value == HEADLINE and not self.min_share


MAIN_RUNS = tuple(Run(value=value) for value in FORMULAS)
EXTRA_RUNS = (Run(value=HEADLINE, min_share=HALF_SHARE),)
RUNS = tuple(chain(MAIN_RUNS, EXTRA_RUNS))


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageInputs:
    package: StudyPackage
    measures: Sequence[FunctionMeasure] = ()
    credits: Sequence[FixCredit] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyInputs:
    deciding: Sequence[PackageInputs] = ()
    beside: Sequence[PackageInputs] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageCounts:
    package: StudyPackage
    judged: int
    fixed: int


@dataclass(frozen=True, slots=True, kw_only=True)
class RunScore:
    run: Run
    estimate: Estimate | None
    placebo: float | None


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageScores:
    counts: PackageCounts
    scores: Sequence[RunScore] = ()


@dataclass(frozen=True, slots=True, kw_only=True)
class RunMerge:
    run: Run
    combined: Combined | None


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyScores:
    deciding: Sequence[PackageScores] = ()
    beside: Sequence[PackageScores] = ()
    merges: Sequence[RunMerge] = ()
    verdict: Verdict = 'cannot be told'


@dataclass(frozen=True, slots=True, kw_only=True)
class Unpacked:
    root: PurePosixPath
    folder: Path

    def find_path(self, file: Path) -> str:
        relative = file.relative_to(self.folder.parent).as_posix()
        return str(self.root.joinpath(relative))

    def measure(self, file: Path) -> Sequence[FunctionMeasure]:
        path = self.find_path(file)
        if not check_source_path(path):
            return ()

        return measure_source(file.read_text(errors='replace'), path)


@dataclass(frozen=True, slots=True, kw_only=True)
class StudyReader:
    clones: Path
    study: BurdenStudy = STUDY

    def measure_package(self, package: StudyPackage) -> Sequence[FunctionMeasure]:
        with unpack_package(self.clones, package, package.measured) as folder:
            unpacked = Unpacked(root=package.folder.parent, folder=folder)
            files = sorted(find_python_files(folder))
            measured = map(unpacked.measure, files)
            return tuple(chain.from_iterable(measured))

    def read(self, package: StudyPackage) -> PackageInputs:
        measures = self.measure_package(package)
        fixes = list_fix_credits(self.clones.joinpath(package.name), package, measures)
        return PackageInputs(package=package, measures=measures, credits=fixes)

    def read_study(self) -> StudyInputs:
        deciding = tuple(map(self.read, self.study.deciding))
        beside = tuple(map(self.read, self.study.beside))
        return StudyInputs(deciding=deciding, beside=beside)


def count_inputs(inputs: PackageInputs) -> PackageCounts:
    credited = list_credited(inputs.credits, 0.0)
    fixed = sum((measure.path, measure.name) in credited for measure in inputs.measures)
    return PackageCounts(package=inputs.package, judged=len(inputs.measures), fixed=fixed)


def score_run(inputs: PackageInputs, run: Run) -> RunScore:
    options = ScoreOptions(value=run.value, min_share=run.min_share)
    estimate = score_package(inputs.measures, inputs.credits, options)
    placebo = score_placebo(inputs.measures, inputs.credits, options)
    return RunScore(run=run, estimate=estimate, placebo=placebo)


def score_inputs(inputs: PackageInputs) -> PackageScores:
    scores = tuple(score_run(inputs, run) for run in RUNS)
    return PackageScores(counts=count_inputs(inputs), scores=scores)


def find_estimate(scores: Sequence[RunScore], run: Run) -> Estimate | None:
    found = next((score for score in scores if score.run == run), None)
    return found.estimate if found else None


def merge_run(deciding: Sequence[PackageScores], run: Run) -> RunMerge:
    estimates = tuple(find_estimate(scored.scores, run) for scored in deciding)
    return RunMerge(run=run, combined=merge_packages(estimates))


def decide_verdict(merges: Sequence[RunMerge]) -> Verdict:
    headline = next(merge for merge in merges if merge.run.is_headline)
    return VerdictPolicy(combined=headline.combined).verdict


def compute_scores(inputs: StudyInputs) -> StudyScores:
    deciding_scores = tuple(map(score_inputs, inputs.deciding))
    merges = tuple(merge_run(deciding_scores, run) for run in RUNS)
    beside_scores = tuple(map(score_inputs, inputs.beside))
    return StudyScores(
        deciding=deciding_scores,
        beside=beside_scores,
        merges=merges,
        verdict=decide_verdict(merges),
    )


def count_study(reader: StudyReader) -> Sequence[PackageCounts]:
    inputs = reader.read_study()
    every = chain(inputs.deciding, inputs.beside)
    return tuple(map(count_inputs, every))


def run_study(reader: StudyReader) -> StudyScores:
    return compute_scores(reader.read_study())
