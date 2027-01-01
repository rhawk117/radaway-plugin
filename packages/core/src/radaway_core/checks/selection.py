"""Every check the settings leave on, rules and detectors alike, and the ones a run picks."""

import dataclasses
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.checks.detectors import build_suite
from radaway_core.checks.errors import UnknownCheckError

if TYPE_CHECKING:
    from collections.abc import Collection, Iterator, Mapping, Sequence
    from pathlib import Path

    from radaway_core.checks.detectors import DetectorSuite
    from radaway_core.checks.pack.domain import Weights
    from radaway_core.checks.rules.domain import RuleHit
    from radaway_core.checks.rules.scan import RuleScanner
    from radaway_core.checks.taxonomy import Principle
    from radaway_core.settings import Configuration


@dataclass(frozen=True, slots=True, kw_only=True)
class CheckSet:
    scanner: RuleScanner
    suite: DetectorSuite
    principles: Mapping[str, Principle] = field(default_factory=dict)
    picked: tuple[str, ...] = ()

    @property
    def names(self) -> Sequence[str]:
        return sorted(self.principles)

    @property
    def configuration(self) -> Configuration:
        return self.scanner.configuration

    def keep_checks(self, names: Collection[str]) -> CheckSet:
        kept = {name: found for name, found in self.principles.items() if name in names}
        return dataclasses.replace(self, suite=self.suite.select_detectors(kept), principles=kept)

    def pick_checks(self, names: Sequence[str]) -> CheckSet:
        if not names:
            return self

        if unknown := set(names).difference(self.principles):
            raise UnknownCheckError(names=sorted(unknown))

        picked = tuple(sorted(names))
        return dataclasses.replace(self.keep_checks(names), picked=picked)

    def scan_rules(self, roots: Sequence[Path]) -> Iterator[RuleHit]:
        return (hit for hit in self.scanner.scan(roots) if hit.rule_id in self.principles)

    def load_notes(self, names: Collection[str]) -> dict[str, str]:
        notes = self.scanner.load_notes()
        return {name: notes[name] for name in names}

    def load_weights(self) -> Weights:
        weights = self.scanner.pack.load_weights()
        return weights.override(self.configuration.settings.weights)


def open_checks(scanner: RuleScanner) -> CheckSet:
    settings = scanner.configuration.settings
    suite = build_suite(settings.limits)
    principles = scanner.load_principles() | suite.principles
    every = CheckSet(scanner=scanner, suite=suite, principles=principles)
    enabled = set(principles).difference(settings.disable)
    return every.keep_checks(enabled)
