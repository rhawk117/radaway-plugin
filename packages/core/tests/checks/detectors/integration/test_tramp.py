"""A parameter is a tramp only when it reaches, by binding, a callee that only forwards it too."""

import builtins
import contextlib
import keyword
import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st
from radaway_core.checks.detectors.domain import Limits
from radaway_core.checks.detectors.tramps import TrampParameters
from radaway_testkit.sources import SourceTree

if TYPE_CHECKING:
    from collections.abc import Generator

    from radaway_core.checks.detectors.domain import Detector

RELAY = """
def save(report):
    return len(report)


def publish(report):
    return save(report)
"""


RELAY_OF_SAME_NAME = (
    RELAY
    + """

def build(report):
    return save(report)
"""
)

RELAY_WITH_BUSY_BUILD = (
    RELAY
    + """

def build(report):
    return len(report)
"""
)

RESERVED = frozenset(('report', 'publish', 'save', 'self', 'run', 'super', 'len'))
CALLER = 'pkg.caller:'


def check_free_name(name: str) -> bool:
    return not keyword.iskeyword(name) and name not in RESERVED and name not in BUILTIN_NAMES


BUILTIN_NAMES = frozenset(dir(builtins))
NAMES = st.from_regex(r'[a-z][a-z_]{2,9}', fullmatch=True).filter(check_free_name)


@pytest.fixture(scope='module')
def tramp_detector() -> Detector:
    return TrampParameters(limits=Limits())


@contextlib.contextmanager
def open_tree() -> Generator[SourceTree]:
    with tempfile.TemporaryDirectory() as folder:
        yield SourceTree(root=Path(folder))


def find_threaded(detector: Detector, caller: str, relay: str = RELAY) -> set[str]:
    with open_tree() as tree:
        corpus = tree.load({'pkg/relay.py': relay, 'pkg/caller.py': caller})
        found = detector.find_problems(corpus)
        return {finding.summary for finding in found if CALLER in finding.summary}


class TestThreadedChains:
    @given(parameter=NAMES)
    def test_a_parameter_handed_to_a_relay_is_threaded(
        self, tramp_detector: Detector, parameter: str
    ) -> None:
        caller = f"""
            from pkg.relay import publish


            def run({parameter}):
                return publish({parameter})
            """
        assert find_threaded(tramp_detector, caller)

    @given(parameter=NAMES, method=NAMES)
    def test_an_own_method_that_relays_threads_it(
        self, tramp_detector: Detector, parameter: str, method: str
    ) -> None:
        assume(parameter != method)
        caller = f"""
            from pkg.relay import save


            class Desk:
                def {method}(self, {parameter}):
                    return save({parameter})

                def run(self, {parameter}):
                    return self.{method}({parameter})
            """
        assert find_threaded(tramp_detector, caller)

    @given(parameter=NAMES)
    def test_a_base_initialiser_that_relays_threads_it(
        self, tramp_detector: Detector, parameter: str
    ) -> None:
        caller = f"""
            from pkg.relay import save


            class Base:
                def __init__(self, {parameter}):
                    self.size = save({parameter})


            class Child(Base):
                def __init__(self, {parameter}):
                    super().__init__({parameter})
            """
        assert find_threaded(tramp_detector, caller)

    @given(parameter=NAMES)
    def test_a_callee_defined_in_the_callers_module_that_relays_threads_it(
        self, tramp_detector: Detector, parameter: str
    ) -> None:
        caller = f"""
            from pkg.relay import save


            def build({parameter}):
                return save({parameter})


            def run({parameter}):
                return build({parameter})
            """
        found = find_threaded(tramp_detector, caller, RELAY_WITH_BUSY_BUILD)
        assert f'{CALLER}run threads {parameter} to a callee that only forwards it too' in found


class TestUnthreadedChains:
    @given(parameter=NAMES, helper=NAMES)
    def test_a_callee_that_uses_the_value_breaks_the_chain(
        self, tramp_detector: Detector, parameter: str, helper: str
    ) -> None:
        caller = f"""
            from pkg.relay import publish


            def {helper}(path):
                return path.strip()


            def run({parameter}):
                target = {helper}({parameter})
                return publish(target)
            """
        assert not find_threaded(tramp_detector, caller)

    @given(parameter=NAMES)
    def test_a_method_call_on_an_unrelated_receiver_is_not_a_relay(
        self, tramp_detector: Detector, parameter: str
    ) -> None:
        caller = f"""
            def run({parameter}):
                return {parameter}.encode().publish({parameter})
            """
        assert not find_threaded(tramp_detector, caller)

    @pytest.mark.regression
    @given(parameter=NAMES)
    def test_a_local_that_shares_a_function_name_is_not_a_relay(
        self, tramp_detector: Detector, parameter: str
    ) -> None:
        caller = f"""
            def run(publish, {parameter}):
                return publish({parameter})
            """
        assert not find_threaded(tramp_detector, caller)

    @pytest.mark.regression
    @given(parameter=NAMES)
    @example(parameter='size').via(
        'a same-named forwarding function in another module made a local caller a tramp'
    )
    def test_a_callee_defined_in_the_callers_module_is_judged_alone(
        self, tramp_detector: Detector, parameter: str
    ) -> None:
        caller = f"""
            def build(value):
                return len(value)


            def run({parameter}):
                return build({parameter})
            """
        assert not find_threaded(tramp_detector, caller, RELAY_OF_SAME_NAME)

    @given(parameter=NAMES)
    def test_a_base_outside_the_package_is_not_a_relay(
        self, tramp_detector: Detector, parameter: str
    ) -> None:
        caller = f"""
            class Failure(Exception):
                def __init__(self, {parameter}):
                    super().__init__({parameter})
            """
        assert not find_threaded(tramp_detector, caller)
