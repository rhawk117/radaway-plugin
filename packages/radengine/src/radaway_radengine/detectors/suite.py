"""The set of detectors one run applies, and the report it produces."""

import operator
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec
from radaway_core.ranking import ALL_RANKED, rank_top
from radaway_core.taxonomy import Principle

from radaway_radengine.detectors.abstraction import LonelyAbstractions, ThinWrappers
from radaway_radengine.detectors.clones import StructuralClones
from radaway_radengine.detectors.cohesion import (
    ImplicitStateMachines,
    LowCohesion,
    NamespaceClasses,
)
from radaway_radengine.detectors.collections_use import (
    AccumulatorLocals,
    CollectionOperators,
    UnmutatedLists,
)
from radaway_radengine.detectors.copies import FieldCopies
from radaway_radengine.detectors.coupling import DataClumps, ImplicitSchema
from radaway_radengine.detectors.density import CommentLoad, CostlyGuardFirst, DenseLines
from radaway_radengine.detectors.discriminator import ScatteredDiscriminator
from radaway_radengine.detectors.domain import Finding
from radaway_radengine.detectors.duplication import (
    PartitionTwice,
    RepeatedErrorMapping,
    RepeatedIndex,
    TestSeamGaps,
)
from radaway_radengine.detectors.enums import SpelledEnumValues
from radaway_radengine.detectors.envy import (
    ConstantDependencies,
    FeatureEnvy,
    ParameterMemberOnly,
)
from radaway_radengine.detectors.flexibility import DeadFlexibility
from radaway_radengine.detectors.imports import HiddenImports, ImportCycles
from radaway_radengine.detectors.nones import DefensiveNones
from radaway_radengine.detectors.procedures import ScriptFunctions
from radaway_radengine.detectors.tramps import TrampParameters

if TYPE_CHECKING:
    from collections.abc import Collection

    from radaway_radengine.corpus.domain import Corpus
    from radaway_radengine.detectors.domain import Detector, Limits


MEASURE_ORDER = operator.attrgetter('measure')

DETECTOR_TYPES = (
    ScatteredDiscriminator,
    DataClumps,
    ImplicitSchema,
    RepeatedErrorMapping,
    DeadFlexibility,
    TrampParameters,
    LonelyAbstractions,
    ThinWrappers,
    StructuralClones,
    FeatureEnvy,
    TestSeamGaps,
    ParameterMemberOnly,
    NamespaceClasses,
    LowCohesion,
    ImplicitStateMachines,
    PartitionTwice,
    RepeatedIndex,
    CostlyGuardFirst,
    ConstantDependencies,
    ImportCycles,
    HiddenImports,
    DenseLines,
    CommentLoad,
    ScriptFunctions,
    CollectionOperators,
    UnmutatedLists,
    AccumulatorLocals,
    SpelledEnumValues,
    DefensiveNones,
    FieldCopies,
)


class DetectionReport(msgspec.Struct, frozen=True, kw_only=True):
    files: int
    skipped: Sequence[str] = ()
    counts: dict[str, int] = msgspec.field(default_factory=dict)
    principles: dict[str, Principle] = msgspec.field(default_factory=dict)
    findings: dict[str, Sequence[Finding]] = msgspec.field(default_factory=dict)


@dataclass(frozen=True, slots=True, kw_only=True)
class DetectorSuite:
    detectors: Sequence[Detector] = ()

    @property
    def detector_names(self) -> Sequence[str]:
        return tuple(detector.name for detector in self.detectors)

    @property
    def principles(self) -> dict[str, Principle]:
        return {detector.name: detector.principle for detector in self.detectors}

    def drop_detectors(self, unwanted: Collection[str]) -> DetectorSuite:
        kept = tuple(detector for detector in self.detectors if detector.name not in unwanted)
        return DetectorSuite(detectors=kept)

    def select_detectors(self, wanted: Sequence[str]) -> DetectorSuite:
        chosen = tuple(
            detector for detector in self.detectors if not wanted or detector.name in wanted
        )
        return DetectorSuite(detectors=chosen)

    def build_report(self, corpus: Corpus, top: int = ALL_RANKED) -> DetectionReport:
        results = {
            detector.name: tuple(detector.find_problems(corpus)) for detector in self.detectors
        }
        ranked = {name: rank_top(found, MEASURE_ORDER, top) for name, found in results.items()}
        counts = {name: len(found) for name, found in results.items()}
        return DetectionReport(
            files=len(corpus.files),
            skipped=corpus.skipped,
            counts=counts,
            principles=self.principles,
            findings=ranked,
        )


def build_suite(limits: Limits) -> DetectorSuite:
    detectors = tuple(detector_type(limits=limits) for detector_type in DETECTOR_TYPES)
    return DetectorSuite(detectors=detectors)
