from hashlib import sha256

from data_platform.layer2_processing.m07_chunking_embedding.domain.packing import pack_units
from data_platform.layer2_processing.m07_chunking_embedding.domain.policies import ChunkPolicy
from data_platform.layer2_processing.m07_chunking_embedding.domain.spans import SourceSpan, SpanRole
from data_platform.layer2_processing.m07_chunking_embedding.domain.units import AtomicUnit, UnitKind


def _unit(identity: str, kind: UnitKind, tokens: int, deps: tuple[str, ...] = ()) -> AtomicUnit:
    text = identity
    span = SourceSpan("s", 0, len(text), SpanRole.PRIMARY, "e", sha256(text.encode()).hexdigest())
    return AtomicUnit(identity, kind, text, tokens, (span,), deps)


def test_condition_dependency_is_included_or_marked_incomplete() -> None:
    condition = _unit("condition", UnitKind.CONDITION, 15)
    exception = _unit("exception", UnitKind.EXCEPTION, 15, ("condition",))
    groups = pack_units(
        (condition, exception),
        ChunkPolicy("p", min_tokens=10, target_tokens=20, hard_max_tokens=25, overlap_tokens=0),
    )
    assert groups
    assert any(group.incomplete_context or group.context_units for group in groups)
