"""The set of detectors one run applies, and the report it produces."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from radaway_core.checks.detectors.abstraction import LonelyAbstractions, ThinWrappers
from radaway_core.checks.detectors.clones import StructuralClones
from radaway_core.checks.detectors.cohesion import (
    ImplicitStateMachines,
    LowCohesion,
    NamespaceClasses,
)
from radaway_core.checks.detectors.collections_use import (
    AccumulatorLocals,
    CollectionOperators,
    UnmutatedLists,
)
from radaway_core.checks.detectors.copies import FieldCopies
from radaway_core.checks.detectors.coupling import DataClumps, ImplicitSchema
from radaway_core.checks.detectors.density import CommentLoad, CostlyGuardFirst, DenseLines
from radaway_core.checks.detectors.discriminator import ScatteredDiscriminator
from radaway_core.checks.detectors.duplication import (
    PartitionTwice,
    RepeatedErrorMapping,
    RepeatedIndex,
    TestSeamGaps,
)
from radaway_core.checks.detectors.enums import SpelledEnumValues
from radaway_core.checks.detectors.envy import (
    ConstantDependencies,
    FeatureEnvy,
    ParameterMemberOnly,
)
from radaway_core.checks.detectors.flexibility import DeadFlexibility
from radaway_core.checks.detectors.imports import HiddenImports, ImportCycles
from radaway_core.checks.detectors.nones import DefensiveNones
from radaway_core.checks.detectors.procedures import ScriptFunctions
from radaway_core.checks.detectors.tramps import TrampParameters

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

    from radaway_core.checks.detectors.domain import Detector, Finding, Limits
    from radaway_core.checks.taxonomy import Principle
    from radaway_core.source.domain import Corpus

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


@dataclass(frozen=True, slots=True, kw_only=True)
class DetectionReport:
    findings: Mapping[str, Sequence[Finding]] = field(default_factory=dict)
    skipped: Sequence[str] = ()

    @property
    def counts(self) -> dict[str, int]:
        return {name: len(found) for name, found in self.findings.items()}


@dataclass(frozen=True, slots=True, kw_only=True)
class DetectorSuite:
    detectors: Sequence[Detector] = ()

    @property
    def detector_names(self) -> Sequence[str]:
        return tuple(detector.name for detector in self.detectors)

    @property
    def principles(self) -> dict[str, Principle]:
        return {detector.name: detector.principle for detector in self.detectors}

    def select_detectors(self, names: Collection[str]) -> DetectorSuite:
        chosen = tuple(detector for detector in self.detectors if detector.name in names)
        return DetectorSuite(detectors=chosen)

    def build_report(self, corpus: Corpus) -> DetectionReport:
        found = {
            detector.name: tuple(detector.find_problems(corpus)) for detector in self.detectors
        }
        return DetectionReport(findings=found, skipped=corpus.skipped)


def build_suite(limits: Limits) -> DetectorSuite:
    detectors = tuple(detector_type(limits=limits) for detector_type in DETECTOR_TYPES)
    return DetectorSuite(detectors=detectors)
