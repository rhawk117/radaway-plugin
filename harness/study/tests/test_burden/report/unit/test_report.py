"""The report words the verdict, every package and the runs beside, with fixed places."""

from pathlib import PurePosixPath

from radaway_study.packages import StudyPackage
from radaway_study.scores import Combined, Estimate
from radaway_study.test_burden.report import RULE, render_counts, render_report
from radaway_study.test_burden.runs import (
    RUNS,
    PackageCounts,
    PackageScores,
    RunMerge,
    RunScore,
    StudyScores,
)

COMMIT = 'a' * 40
CELERY = StudyPackage(
    name='celery', folder=PurePosixPath('celery'), measured=COMMIT, counted_until=COMMIT
)
DJANGO = StudyPackage(
    name='django', folder=PurePosixPath('django'), measured=COMMIT, counted_until=COMMIT
)
ESTIMATE = Estimate(value=0.6, error=0.01)
COMBINED = Combined(average=0.6, low=0.58, high=0.62)
PLACEBO = 0.5


def build_package(package: StudyPackage, estimate: Estimate | None) -> PackageScores:
    counts = PackageCounts(package=package, judged=40, fixed=7)
    scores = tuple(RunScore(run=run, estimate=estimate, placebo=PLACEBO) for run in RUNS)
    return PackageScores(counts=counts, scores=scores)


def build_scores(estimate: Estimate | None) -> StudyScores:
    deciding = build_package(CELERY, estimate)
    beside = build_package(DJANGO, ESTIMATE)
    merges = tuple(RunMerge(run=run, combined=COMBINED) for run in RUNS)
    return StudyScores(
        deciding=(deciding,),
        beside=(beside,),
        merges=merges,
        verdict='passes',
    )


class TestRenderReport:
    def test_the_headline_gives_the_verdict_with_its_average(self) -> None:
        text = render_report(build_scores(ESTIMATE))
        assert (
            'Headline: inputs passes, average over the deciding packages 0.600 (0.580 to 0.620).'
            in text
        )

    def test_the_rule_is_quoted_from_the_readme(self) -> None:
        assert RULE in render_report(build_scores(ESTIMATE))

    def test_a_package_row_holds_its_counts_scores_range(self) -> None:
        text = render_report(build_scores(ESTIMATE))
        assert '| celery | deciding | 40 | 7 | 0.600 | 0.580 to 0.620 | 0.500 |' in text

    def test_a_package_that_cannot_be_scored_still_has_its_row(self) -> None:
        text = render_report(build_scores(None))
        assert '| celery | deciding | 40 | 7 | no score | no score | 0.500 |' in text

    def test_the_beside_package_is_marked_as_not_deciding(self) -> None:
        assert '| django | beside | 40 | 7 |' in render_report(build_scores(ESTIMATE))

    def test_the_formulas_beside_carry_no_verdict(self) -> None:
        text = render_report(build_scores(ESTIMATE))
        _, _, beside = text.partition('## Formulas beside')
        assert 'These runs carry no verdict.' in beside
        assert 'seams' in beside
        assert "SPEC.md's burden in bits" in beside

    def test_the_extra_run_counts_credits_of_half_the_changed_lines(self) -> None:
        text = render_report(build_scores(ESTIMATE))
        _, _, extra = text.partition('## Extra run')
        assert 'credits of at least half the changed lines' in extra

    def test_the_text_holds_no_absolute_path(self) -> None:
        assert '/home' not in render_report(build_scores(ESTIMATE))


class TestRenderCounts:
    def test_the_table_has_counts_without_a_score(self) -> None:
        counts = (PackageCounts(package=CELERY, judged=40, fixed=7),)
        text = render_counts(counts)
        assert '| celery | 40 | 7 |' in text
        assert 'score' not in text.lower()
