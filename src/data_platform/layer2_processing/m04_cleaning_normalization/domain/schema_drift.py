"""Deterministic schema-shape baseline comparison without automatic promotion."""

from dataclasses import asdict, dataclass

from .canonicalization import checksum


@dataclass(frozen=True, slots=True)
class ObservedFieldShape:
    source_path: str
    observed_types: tuple[str, ...]
    occurrence_count: int


@dataclass(frozen=True, slots=True)
class SchemaBaseline:
    baseline_id: str
    version: int
    fields: tuple[ObservedFieldShape, ...]
    checksum: str
    state: str = "ACTIVE"


@dataclass(frozen=True, slots=True)
class DriftFinding:
    code: str
    source_path: str
    expected_types: tuple[str, ...]
    observed_types: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class BaselineCandidate:
    candidate_id: str
    predecessor_baseline_id: str | None
    fields: tuple[ObservedFieldShape, ...]
    findings: tuple[DriftFinding, ...]
    checksum: str
    state: str = "CANDIDATE"


def observe_shapes(records: tuple[dict[str, str], ...]) -> tuple[ObservedFieldShape, ...]:
    types: dict[str, set[str]] = {}
    counts: dict[str, int] = {}
    for record in records:
        for path, observed_type in record.items():
            types.setdefault(path, set()).add(observed_type)
            counts[path] = counts.get(path, 0) + 1
    return tuple(
        ObservedFieldShape(path, tuple(sorted(values)), counts[path])
        for path, values in sorted(types.items())
    )


def compare_baseline(
    baseline: SchemaBaseline | None,
    current: tuple[ObservedFieldShape, ...],
    *,
    observation_count: int,
) -> BaselineCandidate:
    previous = {} if baseline is None else {item.source_path: item for item in baseline.fields}
    observed = {item.source_path: item for item in current}
    findings: list[DriftFinding] = []
    for path in sorted(observed.keys() - previous.keys()):
        findings.append(DriftFinding("FIELD_ADDED", path, (), observed[path].observed_types))
    for path in sorted(previous.keys() - observed.keys()):
        findings.append(DriftFinding("FIELD_REMOVED", path, previous[path].observed_types, ()))
    for path in sorted(previous.keys() & observed.keys()):
        expected = previous[path].observed_types
        actual = observed[path].observed_types
        if len(actual) > 1:
            findings.append(DriftFinding("MIXED_SHAPE", path, expected, actual))
        elif expected != actual:
            findings.append(DriftFinding("TYPE_CHANGED", path, expected, actual))
    material = {
        "predecessor": None if baseline is None else baseline.baseline_id,
        "observation_count": observation_count,
        "fields": [asdict(item) for item in current],
        "findings": [asdict(item) for item in findings],
    }
    candidate_checksum = checksum("L2-M04-BASELINE-CANDIDATE-V1", material)
    return BaselineCandidate(
        candidate_id=checksum("L2-M04-BASELINE-CANDIDATE-ID-V1", material),
        predecessor_baseline_id=None if baseline is None else baseline.baseline_id,
        fields=current,
        findings=tuple(findings),
        checksum=candidate_checksum,
    )


__all__ = [
    "BaselineCandidate",
    "DriftFinding",
    "ObservedFieldShape",
    "SchemaBaseline",
    "compare_baseline",
    "observe_shapes",
]
