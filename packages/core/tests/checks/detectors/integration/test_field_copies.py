"""A function that builds an object by copying most of another object's fields by name."""

from typing import TYPE_CHECKING

from radaway_core.checks.detectors.copies import FieldCopies
from radaway_core.checks.detectors.domain import Limits

if TYPE_CHECKING:
    from collections.abc import Sequence

    from radaway_core.checks.detectors.domain import Finding
    from radaway_testkit.sources import SourceTree

COPIES = """
def convert_weight(weight, file):
    return FunctionWeight(
        file=file, line=weight.line, lines=weight.lines, tests=weight.tests, weight=weight.weight
    )


def load_label(saved):
    return Label(sku=saved['sku'], region=saved['region'], weight=saved['weight'])


class Label:
    def to_dict(self):
        return {'sku': self.sku, 'region': self.region, 'weight': self.weight}

    @classmethod
    def from_order(cls, order, price, count):
        return cls(
            sku=order.sku, region=order.region, weight=order.weight, price=price, count=count, tax=0
        )
"""

OTHER_BUILDS = """
import doctest


def convert_pair(order):
    return Label(sku=order.sku, region=order.region)


def describe_order(order, price, count):
    return Label(
        sku=order.sku, region=order.region, weight=order.weight, price=price, count=count, tax=0,
        total=price * count,
    )


def gather_parts(order, shop, buyer):
    return Label(sku=order.sku, region=shop.region, name=buyer.name)


def rename_fields(order):
    return Label(code=order.sku, place=order.region, grams=order.weight)


def draw_label(order):
    return draw(sku=order.sku, region=order.region, weight=order.weight)


def list_flags():
    return dict(SKIP=doctest.SKIP, ELLIPSIS=doctest.ELLIPSIS, FAIL_FAST=doctest.FAIL_FAST)


def log_order(order):
    print(order)
"""


def read_function_name(finding: Finding) -> str:
    name, _, _ = finding.summary.partition(' ')
    return name


class TestFieldCopies:
    detector = FieldCopies(limits=Limits())

    def find_problems(self, source_tree: SourceTree, code: str) -> Sequence[Finding]:
        corpus = source_tree.load({'pkg/code.py': code})
        return tuple(self.detector.find_problems(corpus))

    def test_objects_copied_by_name_are_reported(self, source_tree: SourceTree) -> None:
        found = self.find_problems(source_tree, COPIES)
        assert set(map(read_function_name, found)) == {
            'pkg.code:convert_weight',
            'pkg.code:load_label',
            'pkg.code:Label.to_dict',
            'pkg.code:Label.from_order',
        }

    def test_the_summary_counts_the_copied_fields(self, source_tree: SourceTree) -> None:
        found = self.find_problems(source_tree, COPIES)
        assert (
            'pkg.code:convert_weight copies 4 of the 5 fields of FunctionWeight from weight, '
            'each by name'
        ) in {finding.summary for finding in found}

    def test_other_ways_to_build_are_quiet(self, source_tree: SourceTree) -> None:
        assert not self.find_problems(source_tree, OTHER_BUILDS)
