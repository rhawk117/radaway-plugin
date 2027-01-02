"""A survey of a whole package: the heaviest findings first, the cheapest to change among equals."""

import itertools
import operator
import statistics
from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec

from radaway_core.report.domain import Owner, ReportKind
from radaway_core.report.services.compose import assign_identifiers, rank_weighted, start_report
from radaway_core.report.services.evidence import SPAN_ORDER, assign_owner, gather_evidence
from radaway_core.report.services.instruments import summarize_reading
from radaway_core.util.ranking import rank_top

if TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

    from radaway_core.measures.dosimeter.domain import Source
    from radaway_core.report.domain import Finding, FunctionWeight, Report
    from radaway_core.report.services.compose import FindingRank
    from radaway_core.report.services.evidence import Evidence
    from radaway_core.report.services.subject import Subject

HEAVY_LIMIT = 15
SURVEY_PREFIX = 'E'
PLAN_SECTION = 'plan'
START_READING = 'start'
NO_FALLOUT = 0
WEIGHT_ORDER = operator.attrgetter('weight')


@dataclass(frozen=True, slots=True, kw_only=True)
class SurveyOrder:
    typical_fallout: int = NO_FALLOUT

    def rank_finding(self, finding: Finding) -> FindingRank:
        fallout = finding.enclosure.weight or self.typical_fallout
        return rank_weighted(finding, fallout)


def create_survey_order(fallouts: Iterable[int]) -> SurveyOrder:
    measured = tuple(fallouts)
    typical = statistics.median_low(measured) if measured else NO_FALLOUT
    return SurveyOrder(typical_fallout=typical)


def list_heavy_functions(weights: Sequence[FunctionWeight]) -> Sequence[FunctionWeight]:
    heaviest = rank_top(weights, WEIGHT_ORDER, HEAVY_LIMIT)
    untested = (weight for weight in weights if weight.is_untested)
    exposed = rank_top(untested, SPAN_ORDER, HEAVY_LIMIT)
    unlisted = (weight for weight in exposed if weight not in heaviest)
    return tuple(itertools.chain(heaviest, unlisted))


def build_package_finding(evidence: Evidence, source: Source) -> Finding:
    return assign_owner(evidence.place_source(source), Owner.PACKAGE)


def build_survey(subject: Subject) -> Report:
    evidence = gather_evidence(subject, ())
    drafts = (build_package_finding(evidence, source) for source in evidence.reading.items)
    order = create_survey_order(map(WEIGHT_ORDER, evidence.weights))
    ranked = sorted(drafts, key=order.rank_finding)
    report = start_report(subject, ReportKind.SURVEY, (PLAN_SECTION,))
    return msgspec.structs.replace(
        report,
        readings={START_READING: summarize_reading(evidence.reading)},
        findings=assign_identifiers(ranked, SURVEY_PREFIX),
        functions=list_heavy_functions(evidence.weights),
    )
