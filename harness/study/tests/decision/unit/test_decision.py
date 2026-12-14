"""A formula's verdict follows the decision rule of the experiment README, margin by margin."""

from typing import TYPE_CHECKING

from hypothesis import example, given
from hypothesis import strategies as st
from radaway_study.decision import DecisionOptions, FormulaEvidence, PackageEvidence
from radaway_study.scores import Combined

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_study.scores import Score

SCORE = st.none() | st.floats(min_value=-1, max_value=1)
SUPPORTING_FILES = 40
ENOUGH_FILES = 30
PASSING = 3
ALL = 4
NEEDED = 5
SEVEN = 7
OPTIONS = DecisionOptions(min_packages=PASSING)
NARROW = Combined(average=0.0, low=-0.01, high=0.01)


def build_package(
    *,
    formula_fixes: Score = 0.5,
    pack_fixes: Score = 0.1,
    formula_churn: Score = 0.4,
    pack_churn: Score = 0.2,
    fixed_files: int = SUPPORTING_FILES,
) -> PackageEvidence:
    return PackageEvidence(
        formula_fixes=formula_fixes,
        pack_fixes=pack_fixes,
        formula_churn=formula_churn,
        pack_churn=pack_churn,
        fixed_files=fixed_files,
        options=OPTIONS,
    )


def build_trailing_package(fixed_files: int = SUPPORTING_FILES) -> PackageEvidence:
    return build_package(formula_fixes=0.3, pack_fixes=0.3, fixed_files=fixed_files)


SUPPORTING = build_package()
TRAILING = build_trailing_package()
CHURN_TRAILING = build_package(formula_churn=0.1, pack_churn=0.3)
FEW_FIXED = build_trailing_package(ENOUGH_FILES - 1)


def build_mix(supporting: int) -> Sequence[PackageEvidence]:
    return (SUPPORTING,) * supporting + (TRAILING,) * (ALL - supporting)


def build_formula(
    packages: Sequence[PackageEvidence],
    combined: Combined | None = NARROW,
    combined_lead: Combined | None = NARROW,
) -> FormulaEvidence:
    return FormulaEvidence(
        packages=packages,
        combined=combined,
        combined_lead=combined_lead,
        options=OPTIONS,
    )


def build_range(*, high: float) -> Combined:
    return Combined(average=high, low=high, high=high)


def expect_support(package: PackageEvidence) -> bool:
    formula_fixes, pack_fixes = package.formula_fixes, package.pack_fixes
    formula_churn, pack_churn = package.formula_churn, package.pack_churn
    if formula_fixes is None or pack_fixes is None:
        return False

    if formula_churn is None or pack_churn is None:
        return False

    margins = formula_fixes >= 0.10 and formula_fixes - pack_fixes >= 0.05
    return margins and formula_churn > pack_churn


class TestPackageEvidence:
    @given(
        formula_fixes=SCORE,
        pack_fixes=SCORE,
        formula_churn=SCORE,
        pack_churn=SCORE,
    )
    @example(formula_fixes=0.10, pack_fixes=0.05, formula_churn=0.2, pack_churn=0.1)
    @example(formula_fixes=0.10, pack_fixes=0.05, formula_churn=0.2, pack_churn=0.2)
    @example(formula_fixes=0.5, pack_fixes=0.1, formula_churn=None, pack_churn=0.1)
    def test_support_follows_the_rule(
        self,
        *,
        formula_fixes: Score,
        pack_fixes: Score,
        formula_churn: Score,
        pack_churn: Score,
    ) -> None:
        package = build_package(
            formula_fixes=formula_fixes,
            pack_fixes=pack_fixes,
            formula_churn=formula_churn,
            pack_churn=pack_churn,
        )
        assert package.supports_formula == expect_support(package)

    def test_exactly_the_margins_support(self) -> None:
        assert build_package(formula_fixes=0.10, pack_fixes=0.05).supports_formula

    def test_a_score_just_under_its_margin_does_not_support(self) -> None:
        assert not build_package(formula_fixes=0.0999, pack_fixes=0.0).supports_formula

    def test_a_lead_just_under_its_margin_does_not_support(self) -> None:
        assert not build_package(formula_fixes=0.5, pack_fixes=0.4501).supports_formula

    def test_equal_churn_scores_do_not_support(self) -> None:
        assert not build_package(formula_churn=0.3, pack_churn=0.3).supports_formula

    def test_trailing_on_churn_does_not_support(self) -> None:
        assert not build_package(formula_churn=0.1, pack_churn=0.3).supports_formula

    def test_a_missing_score_means_no_lead(self) -> None:
        assert build_package(pack_fixes=None).lead is None

    def test_the_lead_is_the_formula_score_minus_the_pack_score(self) -> None:
        assert build_package(formula_fixes=0.5, pack_fixes=0.25).lead == 0.25

    def test_exactly_thirty_fixed_files_are_enough(self) -> None:
        assert build_package(fixed_files=ENOUGH_FILES).has_enough_fixed_files

    def test_one_fewer_than_thirty_fixed_files_are_not_enough(self) -> None:
        assert not build_package(fixed_files=ENOUGH_FILES - 1).has_enough_fixed_files


class TestFormulaPasses:
    three_of_four = (SUPPORTING,) * PASSING + (TRAILING,)
    three_supporting = (SUPPORTING,) * PASSING
    few_fixed_three_of_four = (build_package(fixed_files=1),) * PASSING + (
        build_trailing_package(1),
    )
    two_of_four = (SUPPORTING,) * 2 + (TRAILING,) * 2
    two_beside_churn_trailing = (SUPPORTING,) * 2 + (CHURN_TRAILING,) * 2
    all_churn_trailing = (CHURN_TRAILING,) * ALL
    reaching = build_range(high=0.5)

    @given(supporting=st.integers(min_value=0, max_value=4))
    @example(supporting=3)
    @example(supporting=2)
    def test_three_supporting_packages_pass(self, supporting: int) -> None:
        verdict = build_formula(build_mix(supporting)).verdict
        assert (verdict == 'passes') == (supporting >= 3)

    def test_exactly_three_of_four_pass(self) -> None:
        assert build_formula(self.three_of_four).verdict == 'passes'

    def test_a_pass_stays_a_pass_when_few_files_were_fixed(self) -> None:
        assert build_formula(self.few_fixed_three_of_four).verdict == 'passes'

    def test_a_pass_stays_a_pass_when_the_range_reaches_the_margins(self) -> None:
        formula = build_formula(self.three_supporting, self.reaching, self.reaching)
        assert formula.verdict == 'passes'

    def test_two_supporting_packages_do_not_pass(self) -> None:
        assert build_formula(self.two_of_four).verdict == 'fails'

    def test_a_package_that_trails_on_churn_is_not_support(self) -> None:
        assert build_formula(self.two_beside_churn_trailing).supporting_packages == 2

    def test_three_packages_that_meet_the_margins_but_trail_on_churn_fail(self) -> None:
        assert build_formula(self.all_churn_trailing).verdict == 'fails'


class TestFormulaFixedFiles:
    three_with_few = (TRAILING,) * PASSING + (FEW_FIXED,)
    two_with_few = (TRAILING,) * 2 + (FEW_FIXED,) * 2
    two_with_edge = (TRAILING,) * 2 + (
        build_trailing_package(ENOUGH_FILES),
        build_trailing_package(1),
    )

    def test_exactly_three_packages_with_thirty_files_can_fail(self) -> None:
        assert build_formula(self.three_with_few).verdict == 'fails'

    def test_two_packages_with_thirty_files_cannot_be_told(self) -> None:
        assert build_formula(self.two_with_few).verdict == 'cannot be told'

    def test_exactly_thirty_fixed_files_count_toward_the_three_packages(self) -> None:
        assert build_formula(self.two_with_edge).verdict == 'fails'


class TestFormulaRange:
    all_trailing = (TRAILING,) * ALL

    def test_a_range_high_at_both_margins_cannot_be_told(self) -> None:
        formula = build_formula(self.all_trailing, build_range(high=0.1), build_range(high=0.05))
        assert formula.verdict == 'cannot be told'

    def test_a_range_under_the_score_margin_fails(self) -> None:
        formula = build_formula(self.all_trailing, build_range(high=0.0999), build_range(high=0.5))
        assert formula.verdict == 'fails'

    def test_a_range_under_the_lead_margin_fails(self) -> None:
        formula = build_formula(self.all_trailing, build_range(high=0.5), build_range(high=0.0499))
        assert formula.verdict == 'fails'

    def test_no_combined_range_cannot_be_told(self) -> None:
        assert build_formula(self.all_trailing, None, None).verdict == 'cannot be told'

    def test_no_combined_score_range_cannot_be_told_when_the_lead_reaches(self) -> None:
        formula = build_formula(self.all_trailing, None, build_range(high=0.05))
        assert formula.verdict == 'cannot be told'

    def test_no_combined_score_range_fails_when_the_lead_range_is_under(self) -> None:
        formula = build_formula(self.all_trailing, None, build_range(high=0.0499))
        assert formula.verdict == 'fails'


class TestFiveFromSeven:
    seven_options = DecisionOptions(min_packages=NEEDED)

    def build_seven(self, supporting: int) -> FormulaEvidence:
        packages = (SUPPORTING,) * supporting + (TRAILING,) * (SEVEN - supporting)
        return FormulaEvidence(
            packages=packages, combined=NARROW, combined_lead=NARROW, options=self.seven_options
        )

    def test_five_of_seven_pass(self) -> None:
        assert self.build_seven(NEEDED).verdict == 'passes'

    def test_four_of_seven_do_not_pass(self) -> None:
        assert self.build_seven(NEEDED - 1).verdict == 'fails'

    def test_the_options_of_a_package_set_its_margins(self) -> None:
        strict = DecisionOptions(min_packages=NEEDED, min_score=0.9)
        package = PackageEvidence(
            formula_fixes=0.5,
            pack_fixes=0.1,
            formula_churn=0.4,
            pack_churn=0.2,
            fixed_files=SUPPORTING_FILES,
            options=strict,
        )
        assert not package.supports_formula
