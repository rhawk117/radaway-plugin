"""The pack's fixtures and the outputs they must keep producing: hits, counts, fallout."""

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from radaway_core.checks.detectors import Limits, build_suite
from radaway_core.checks.rules.scan import RuleScanner
from radaway_core.measures.fallout import weigh_package
from radaway_core.source import load_corpus
from radaway_core.util.encoding import format_json

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.checks.rules.domain import RuleHit

ENCODING = 'utf-8'
RULE_FIXTURES = ('smells', 'relational', 'clean')
DETECTOR_FIXTURES = ('smells', 'relational/shop', 'relational/tests')
FALLOUT_FIXTURES = ('fallout/ledger', 'fallout/tests')
RULES_FILE = 'expected-rules.txt'
DETECTORS_FILE = 'expected-analysis.json'
FALLOUT_FILE = 'expected-fallout.json'
PACK_FIXTURES = Path(__file__).parents[2].joinpath('fixtures', 'pack')


@dataclass(frozen=True, slots=True, kw_only=True)
class FixtureSet:
    root: Path
    scanner: RuleScanner

    def locate_fixtures(self, names: Sequence[str]) -> Sequence[Path]:
        return tuple(self.root.joinpath(name) for name in names)

    def label_hit(self, hit: RuleHit) -> str:
        relative = hit.path.relative_to(self.root.resolve()).as_posix()
        return f'{hit.rule_id} {relative}:{hit.line}'

    def render_rule_labels(self) -> str:
        hits = self.scanner.scan(self.locate_fixtures(RULE_FIXTURES))
        labels = sorted(map(self.label_hit, hits))
        return '\n'.join(labels) + '\n'

    def render_detector_counts(self) -> str:
        corpus = load_corpus(self.locate_fixtures(DETECTOR_FIXTURES))
        report = build_suite(Limits()).build_report(corpus)
        ordered = sorted(report.counts.items())
        counts = dict(ordered)
        return format_json(counts) + '\n'

    def render_fallout(self) -> str:
        report = weigh_package(self.locate_fixtures(FALLOUT_FIXTURES))
        return format_json(report) + '\n'

    def render_expected(self) -> dict[str, str]:
        return {
            RULES_FILE: self.render_rule_labels(),
            DETECTORS_FILE: self.render_detector_counts(),
            FALLOUT_FILE: self.render_fallout(),
        }

    def write_expected(self) -> list[Path]:
        rendered = self.render_expected()
        targets = {self.root.joinpath(name): text for name, text in rendered.items()}
        for target, text in targets.items():
            target.write_text(text, encoding=ENCODING)
        return sorted(targets)


def create_fixture_set(root: Path) -> FixtureSet:
    return FixtureSet(root=root, scanner=RuleScanner())


def main() -> int:
    fixture_set = create_fixture_set(PACK_FIXTURES)
    written = fixture_set.write_expected()
    print(*written, sep='\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
