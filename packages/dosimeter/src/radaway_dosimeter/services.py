"""Takes a reading: prices every rule hit and detector finding in scope, then grades the dose."""

import itertools
import operator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.grouping import group_by
from radaway_core.lines import count_files_lines
from radaway_core.taxonomy import measure_reach
from radaway_radengine.corpus import load_corpus
from radaway_radengine.detectors import build_suite

from radaway_dosimeter.domain import Reading, Source

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence
    from pathlib import Path

    from radaway_astgrep import RuleHit, RuleScanner, Weights
    from radaway_core.taxonomy import Principle
    from radaway_radengine.detectors import DetectorSuite, Finding

    from radaway_dosimeter.scope import Scope

SOURCE_ORDER = operator.attrgetter('file', 'line', 'kind', 'summary')
WEIGHT_PART = operator.attrgetter('weight')
KIND_KEY = operator.attrgetter('kind')
PRINCIPLE_KEY = operator.attrgetter('principle')


@dataclass(frozen=True, slots=True, kw_only=True, order=True)
class TotalRank:
    negated_weight: int
    name: str


def rank_total(item: tuple[str, int]) -> TotalRank:
    name, weight = item
    return TotalRank(negated_weight=-weight, name=name)


def rank_totals(totals: Mapping[str, int]) -> dict[str, int]:
    ranked = sorted(totals.items(), key=rank_total)
    return dict(ranked)


def rank_by(sources: Sequence[Source], key: Callable[[Source], str]) -> dict[str, int]:
    grouped = group_by(sources, key)
    totals = {name: sum(map(WEIGHT_PART, found)) for name, found in grouped.items()}
    return rank_totals(totals)


def build_rule_source(hit: RuleHit, *, weight: int, principle: Principle) -> Source:
    return Source(
        kind=hit.rule_id,
        file=str(hit.path),
        line=hit.line,
        weight=weight,
        summary=hit.message,
        principle=principle,
        reach=measure_reach(principle, (hit.file,)),
    )


@dataclass(frozen=True, slots=True, kw_only=True)
class Dosimeter:
    weights: Weights
    scanner: RuleScanner
    suite: DetectorSuite
    scope: Scope
    packages: Sequence[Path] = ()
    principles: Mapping[str, Principle] = field(default_factory=dict)

    def weigh_rule_hit(self, hit: RuleHit) -> Source | None:
        if not self.scope.check_counted(hit.path):
            return None

        weight = self.weights.weigh_rule(hit.severity)
        return build_rule_source(hit, weight=weight, principle=self.principles[hit.rule_id])

    def weigh_finding(self, finding: Finding) -> Source | None:
        site = self.scope.pick_counted_site(finding.sites)
        if site is None:
            return None

        principle = self.principles[finding.detector]
        files = tuple(place.file for place in finding.sites)
        return Source(
            kind=finding.detector,
            file=str(self.scope.sites[site.file]),
            line=site.line,
            weight=self.weights.weigh_detector(finding.detector),
            summary=finding.summary,
            principle=principle,
            reach=measure_reach(principle, files),
        )

    def weigh_rule_hits(self) -> Iterator[Source | None]:
        return map(self.weigh_rule_hit, self.scanner.scan(self.packages))

    def weigh_findings(self) -> Iterator[Source | None]:
        corpus = load_corpus(self.scope.roots, self.scanner.configuration)
        report = self.suite.build_report(corpus)
        findings = itertools.chain.from_iterable(report.findings.values())
        return map(self.weigh_finding, findings)

    def gather_sources(self) -> list[Source]:
        weighed = itertools.chain(self.weigh_rule_hits(), self.weigh_findings())
        return sorted(filter(None, weighed), key=SOURCE_ORDER)

    def count_code_lines(self) -> int:
        excluded = self.scanner.configuration.check_excluded
        files = self.scope.list_code_files()
        measured = tuple(path for path in files if not excluded(path))
        return count_files_lines(measured)

    def take_reading(self) -> Reading:
        sources = self.gather_sources()
        weight = sum(source.weight for source in sources)
        code_lines = self.count_code_lines()
        dose = self.weights.measure_dose(weight, code_lines)
        grade = self.weights.place_dose(dose)
        return Reading(
            dose=dose,
            grade=self.weights.grade.index(grade),
            sickness=grade.name,
            verdict=grade.verdict,
            weight=weight,
            findings=len(sources),
            code_lines=code_lines,
            by_kind=rank_by(sources, KIND_KEY),
            by_principle=rank_by(sources, PRINCIPLE_KEY),
            scope=self.scope.list_files(),
            items=sources,
        )


def create_dosimeter(*, scanner: RuleScanner, scope: Scope, packages: Sequence[Path]) -> Dosimeter:
    settings = scanner.configuration.settings
    weights = scanner.pack.load_weights().override(settings.weights)
    suite = build_suite(settings.limits).drop_detectors(settings.disable)
    principles = scanner.load_principles() | suite.principles
    return Dosimeter(
        weights=weights,
        scanner=scanner,
        suite=suite,
        scope=scope,
        packages=packages,
        principles=principles,
    )
