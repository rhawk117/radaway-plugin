"""The reader judges the functions of a clone and credits the fix to the same paths."""

from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import pytest
from radaway_study.packages import StudyPackage
from radaway_test_burden import runs
from radaway_test_burden.runs import StudyReader, count_study, run_study
from radaway_testkit.clones import ALPHA_FIXED, BASE, MODULE, create_demo_repository

if TYPE_CHECKING:
    from pathlib import Path


@dataclass(slots=True, kw_only=True, frozen=True)
class FixedClone:
    reader: StudyReader
    package: StudyPackage


@pytest.fixture
def fixed_clone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> FixedClone:
    repository = create_demo_repository(tmp_path, 'demo', BASE)
    measured = repository.read_head()
    repository.write_files({MODULE: ALPHA_FIXED})
    repository.commit_all('fix: wrong step')
    package = StudyPackage(
        name='demo',
        folder=PurePosixPath('src/demo'),
        measured=measured,
        counted_until=repository.read_head(),
    )
    monkeypatch.setattr(runs, 'DECIDING', (package,))
    monkeypatch.setattr(runs, 'BESIDE', ())
    return FixedClone(reader=StudyReader(clones=tmp_path), package=package)


class TestStudyReader:
    def test_the_judged_functions_carry_the_repository_path(self, fixed_clone: FixedClone) -> None:
        measures = fixed_clone.reader.measure_package(fixed_clone.package)
        paths = {measure.path for measure in measures}
        assert paths == {MODULE}

    def test_every_credited_path_is_a_judged_path(self, fixed_clone: FixedClone) -> None:
        [inputs] = fixed_clone.reader.read_study().deciding
        judged = {(measure.path, measure.name) for measure in inputs.measures}
        credited = {(credit.path, credit.name) for credit in inputs.credits}
        assert credited <= judged

    def test_only_the_changed_function_is_credited(self, fixed_clone: FixedClone) -> None:
        [inputs] = fixed_clone.reader.read_study().deciding
        [credit] = inputs.credits
        assert credit.name == 'alpha'


class TestCountStudy:
    def test_the_changed_function_is_counted_fixed(self, fixed_clone: FixedClone) -> None:
        [counts] = count_study(fixed_clone.reader)
        assert counts.fixed == 1

    def test_the_unchanged_function_stays_unfixed(self, fixed_clone: FixedClone) -> None:
        [counts] = count_study(fixed_clone.reader)
        assert counts.judged - counts.fixed == 1


class TestRunStudy:
    def test_a_run_returns_the_package_counts(self, fixed_clone: FixedClone) -> None:
        [scored] = run_study(fixed_clone.reader).deciding
        assert scored.counts.package == fixed_clone.package

    def test_a_run_scores_every_run(self, fixed_clone: FixedClone) -> None:
        [scored] = run_study(fixed_clone.reader).deciding
        assert len(scored.scores) == len(runs.RUNS)
