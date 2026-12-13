"""The verdict on one formula, decided from its package scores under the README's decision rule."""

from dataclasses import dataclass, field
from operator import attrgetter
from typing import TYPE_CHECKING, Literal

from radaway_placement.scores import is_score

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_placement.scores import Combined, Score

type Verdict = Literal['passes', 'fails', 'cannot be told']


@dataclass(frozen=True, slots=True, kw_only=True)
class DecisionOptions:
    min_score: float = 0.10
    min_lead: float = 0.05
    min_packages: int = 3
    min_fixed_files: int = 30


@dataclass(frozen=True, slots=True, kw_only=True)
class PackageEvidence:
    formula_fixes: Score
    pack_fixes: Score
    formula_churn: Score
    pack_churn: Score
    fixed_files: int
    options: DecisionOptions = field(default_factory=DecisionOptions)

    @property
    def lead(self) -> Score:
        if not is_score(self.formula_fixes):
            return None

        if not is_score(self.pack_fixes):
            return None

        return self.formula_fixes - self.pack_fixes

    @property
    def is_scored(self) -> bool:
        scores = (self.formula_fixes, self.pack_fixes, self.formula_churn, self.pack_churn)
        return all(map(is_score, scores))

    @property
    def leads_on_churn(self) -> bool:
        if not is_score(self.formula_churn):
            return False

        if not is_score(self.pack_churn):
            return False

        return self.formula_churn > self.pack_churn

    @property
    def has_high_score(self) -> bool:
        if not is_score(self.formula_fixes):
            return False

        return self.formula_fixes >= self.options.min_score

    @property
    def has_wide_lead(self) -> bool:
        lead = self.lead
        if not is_score(lead):
            return False

        return lead >= self.options.min_lead

    @property
    def meets_margins(self) -> bool:
        return self.has_high_score and self.has_wide_lead

    @property
    def supports_formula(self) -> bool:
        return self.is_scored and self.meets_margins and self.leads_on_churn

    @property
    def has_enough_fixed_files(self) -> bool:
        return self.fixed_files >= self.options.min_fixed_files


@dataclass(frozen=True, slots=True, kw_only=True)
class FormulaEvidence:
    packages: Sequence[PackageEvidence] = field(default_factory=tuple)
    combined: Combined | None
    combined_lead: Combined | None
    options: DecisionOptions = field(default_factory=DecisionOptions)

    @property
    def supporting_packages(self) -> int:
        supporting = map(attrgetter('supports_formula'), self.packages)
        return sum(supporting)

    @property
    def fixed_packages(self) -> int:
        fixed = map(attrgetter('has_enough_fixed_files'), self.packages)
        return sum(fixed)

    @property
    def passes(self) -> bool:
        return self.supporting_packages >= self.options.min_packages

    @property
    def has_enough_fixed_packages(self) -> bool:
        return self.fixed_packages >= self.options.min_packages

    @property
    def range_reaches_score(self) -> bool:
        if self.combined is None:
            return True

        return self.combined.high >= self.options.min_score

    @property
    def range_reaches_lead(self) -> bool:
        if self.combined_lead is None:
            return True

        return self.combined_lead.high >= self.options.min_lead

    @property
    def range_reaches_margins(self) -> bool:
        return self.range_reaches_score and self.range_reaches_lead

    @property
    def verdict(self) -> Verdict:
        if self.passes:
            return 'passes'

        if not self.has_enough_fixed_packages or self.range_reaches_margins:
            return 'cannot be told'

        return 'fails'
