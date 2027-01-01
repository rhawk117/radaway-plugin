"""Every detector names the design principle its findings break."""

from radaway_core.checks.detectors import Limits, build_suite
from radaway_core.checks.taxonomy import Principle


def test_every_detector_names_its_principle() -> None:
    suite = build_suite(Limits())
    named = {detector: Principle(principle) for detector, principle in suite.principles.items()}
    assert set(named) == set(suite.detector_names)
