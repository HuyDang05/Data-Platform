from dataclasses import replace

import pytest
from tests.layer4.context_evidence_composer_support import sha

from data_platform.layer4.context_evidence_composer.domain import (
    CanonicalEvidence,
    CompositionError,
    EvidenceIdentity,
    deduplicate,
)


def _item() -> CanonicalEvidence:
    identity = EvidenceIdentity(
        "org",
        "scope",
        "manifest",
        1,
        sha("1"),
        "artifact",
        1,
        sha("2"),
        "STRUCTURED_ITEM",
        "item",
        1,
        sha("3"),
    )
    return CanonicalEvidence(identity, "step", 1, "binding", "INTERNAL", {"value": 1})


def test_exact_identity_dedupes_and_immutable_mismatch_rejects() -> None:
    item = _item()
    assert deduplicate((item, item)) == (item,)
    with pytest.raises(CompositionError):
        deduplicate((item, replace(item, payload={"value": 2})))


def test_scope_is_part_of_identity() -> None:
    item = _item()
    other = replace(item, identity=replace(item.identity, scope_key="other"))
    assert len(deduplicate((item, other))) == 2
