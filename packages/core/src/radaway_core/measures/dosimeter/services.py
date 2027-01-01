"""Takes a reading: prices every rule hit and detector finding in scope, then grades the dose."""

import itertools
import operator
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.checks.taxonomy import measure_reach
from radaway_core.measures.dosimeter.domain import Reading, Source
from radaway_core.source import Corpus, Site, load_corpus
from radaway_core.source.exports import check_export_only
from radaway_core.source.lines import count_files_lines
from radaway_core.util.grouping import group_by

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping, Sequence
    from pathlib import Path

    from radaway_core.checks.detectors import Finding
    from radaway_core.checks.pack.domain import Weights
    from radaway_core.checks.rules.domain import RuleHit
    from radaway_core.checks.selection import CheckSet
    from radaway_core.checks.taxonomy import Principle
    from radaway_core.measures.dosimeter.scope import Scope

SOURCE_ORDER = operator.attrgetter('file', 'line', 'kind', 'summary')
WEIGHT_PART = operator.attrgetter('weight')
KIND_KEY = operator.attrgetter('kind')
PRINCIPLE_KEY = operator.attrgetter('principle')
PLACE_KEY = operator.attrgetter('file', 'line')
WHOLE_FILE = operator.attrgetter('is_whole_file')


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


def pick_heaviest(sources: Sequence[Source]) -> Source:
    return max(sources, key=WEIGHT_PART)


def select_charged(sources: Sequence[Source]) -> Sequence[Source]:
    whole_file = filter(WHOLE_FILE, sources)
    placed = itertools.filterfalse(WHOLE_FILE, sources)
    by_place = group_by(placed, PLACE_KEY)
    heaviest = map(pick_heaviest, by_place.values())
    return tuple(itertools.chain(whole_file, heaviest))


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
    checks: CheckSet
    scope: Scope
    corpus: Corpus = field(default_factory=Corpus)

    def weigh_rule_hit(self, hit: RuleHit) -> Source | None:
        if not self.scope.check_counted(hit.path):
            return None

        weight = self.weights.weigh_rule(hit.severity)
        return build_rule_source(hit, weight=weight, principle=self.checks.principles[hit.rule_id])

    def place_site(self, site: Site) -> Site:
        return Site(file=str(self.scope.sites[site.file]), line=site.line)

    def weigh_finding(self, finding: Finding) -> Source | None:
        if (site := self.scope.pick_counted_site(finding.sites)) is None:
            return None

        principle = self.checks.principles[finding.detector]
        placed = self.place_site(site)
        sites = tuple(map(self.place_site, finding.sites))
        files = tuple(place.file for place in finding.sites)
        return Source(
            kind=finding.detector,
            file=placed.file,
            line=placed.line,
            weight=self.weights.weigh_detector(finding.detector),
            summary=finding.summary,
            principle=principle,
            reach=measure_reach(principle, files),
            measure=finding.measure,
            sites=sites,
        )

    def weigh_rule_hits(self) -> Iterator[Source | None]:
        return map(self.weigh_rule_hit, self.checks.scan_rules(self.scope.roots))

    def weigh_findings(self) -> Iterator[Source | None]:
        report = self.checks.suite.build_report(self.corpus)
        findings = itertools.chain.from_iterable(report.findings.values())
        return map(self.weigh_finding, findings)

    def gather_sources(self) -> list[Source]:
        weighed = itertools.chain(self.weigh_rule_hits(), self.weigh_findings())
        return sorted(filter(None, weighed), key=SOURCE_ORDER)

    def list_export_files(self) -> set[Path]:
        exporting = (source for source in self.corpus.files if check_export_only(source.tree.body))
        return {self.scope.sites[source.path] for source in exporting}

    def count_code_lines(self) -> int:
        excluded = self.checks.configuration.check_excluded
        found = self.scope.list_code_files()
        files = tuple(itertools.filterfalse(excluded, found))
        exporting = self.list_export_files()
        working = tuple(path for path in files if path not in exporting)
        return count_files_lines(working or files)

    def take_reading(self) -> Reading:
        sources = self.gather_sources()
        charged = select_charged(sources)
        weight = sum(map(WEIGHT_PART, charged))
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
            by_kind=rank_by(charged, KIND_KEY),
            by_principle=rank_by(charged, PRINCIPLE_KEY),
            scope=self.scope.list_files(),
            only=self.checks.picked,
            skipped=self.corpus.skipped,
            items=sources,
        )


def create_dosimeter(checks: CheckSet, scope: Scope) -> Dosimeter:
    corpus = load_corpus(scope.roots, checks.configuration)
    return Dosimeter(weights=checks.load_weights(), checks=checks, scope=scope, corpus=corpus)
