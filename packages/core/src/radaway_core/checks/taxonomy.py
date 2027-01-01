"""How a finding is classified: the design principle it breaks, and how far its sites reach."""

from enum import StrEnum, auto
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


class Principle(StrEnum):
    DRY = 'dry'
    YAGNI = 'yagni'
    KISS = 'kiss'
    SINGLE_RESPONSIBILITY = 'single-responsibility'
    LAW_OF_DEMETER = 'law-of-demeter'
    TELL_DONT_ASK = 'tell-dont-ask'
    FAIL_FAST = 'fail-fast'
    TESTABILITY = 'testability'
    INTENTION_REVEALING_NAMES = 'intention-revealing-names'


class Reach(StrEnum):
    ALPHA = auto()
    BETA = auto()
    GAMMA = auto()
    NEUTRON = auto()


def measure_reach(principle: Principle, files: Sequence[str]) -> Reach:
    if len(files) > 1 and principle is Principle.DRY:
        return Reach.NEUTRON

    if len(set(files)) > 1:
        return Reach.GAMMA

    if len(files) > 1:
        return Reach.BETA

    return Reach.ALPHA
