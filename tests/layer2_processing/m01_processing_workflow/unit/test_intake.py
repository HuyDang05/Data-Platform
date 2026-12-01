# ruff: noqa: ANN001

from datetime import timedelta

import pytest

from data_platform.layer2_processing.m01_processing_workflow.domain.errors import QuarantineError
from data_platform.layer2_processing.m01_processing_workflow.domain.intake import (
    validate_manifest_event,
)


def test_valid_manifest_passes(manifest_event) -> None:
    assert (
        validate_manifest_event(manifest_event, now=manifest_event.occurred_at).kind
        == "MANIFEST_PUBLISHED"
    )


def test_expired_reference_fails_closed(manifest_event) -> None:
    payload = manifest_event.payload
    expired = payload.read_reference.model_copy(
        update={"expires_at": manifest_event.occurred_at - timedelta(seconds=1)}
    )
    event = manifest_event.model_copy(
        update={"payload": payload.model_copy(update={"read_reference": expired})}
    )
    with pytest.raises(QuarantineError, match="REFERENCE-INACTIVE"):
        validate_manifest_event(event, now=manifest_event.occurred_at)


@pytest.mark.parametrize(
    ("event_update", "code"),
    [
        ({"event_type": "layer1.source.status-changed.v1"}, "UNSUPPORTED-CONTRACT"),
        ({"organization_id": "wrong-org"}, "BINDING-MISMATCH"),
        ({"aggregate_version": 999}, "AGGREGATE-MISMATCH"),
    ],
)
def test_envelope_mismatch_matrix(manifest_event, event_update, code) -> None:
    with pytest.raises(QuarantineError, match=code):
        validate_manifest_event(
            manifest_event.model_copy(update=event_update), now=manifest_event.occurred_at
        )


def test_reference_capability_and_asset_matrix(manifest_event) -> None:
    payload = manifest_event.payload
    denied = payload.read_reference.model_copy(update={"capabilities": ("READ_METADATA",)})
    with pytest.raises(QuarantineError, match="CAPABILITY"):
        validate_manifest_event(
            manifest_event.model_copy(
                update={"payload": payload.model_copy(update={"read_reference": denied})}
            ),
            now=manifest_event.occurred_at,
        )
    asset = payload.published_assets[0]
    cases = (
        ((asset, asset), "DUPLICATE-ASSET"),
        ((asset.model_copy(update={"eligibility_decision": "REJECTED"}),), "ASSET-INELIGIBLE"),
        ((asset.model_copy(update={"mime_type": "application/json"}),), "UNSUPPORTED-MIME"),
        ((asset.model_copy(update={"data_kind": "UNKNOWN"}),), "UNSUPPORTED-DATA-KIND"),
    )
    for assets, code in cases:
        event = manifest_event.model_copy(
            update={"payload": payload.model_copy(update={"published_assets": assets})}
        )
        with pytest.raises(QuarantineError, match=code):
            validate_manifest_event(event, now=manifest_event.occurred_at)
