"""Generate the Wave 1 M02 collection schemas and deterministic examples."""

from __future__ import annotations

import json
from pathlib import Path

from data_platform.layer2.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2.database_api_mcp_ingestion.public.v1 import (
    RawEnvelopeBatchReferenceV1,
    RawEnvelopeCollectionPageRequestV1,
    RawEnvelopeCollectionPageV1,
    RawEnvelopeCollectionReferenceV1,
    RawEnvelopeCollectionResolveRequestV1,
)

ROOT = Path(__file__).resolve().parents[1] / "specs" / "007-l2-m02-database-api-mcp-ingestion"
CONTRACTS = ROOT / "contracts"
EXAMPLES = CONTRACTS / "examples"


def _write(path: Path, value: object) -> None:
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    checksum = "a" * 64
    root_id = "00000000-0000-0000-0000-000000000020"
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=root_id,
        artifact_kind="RAW_ENVELOPE_COLLECTION",
        artifact_version=1,
        checksum_sha256=checksum,
    )
    reference = RawEnvelopeCollectionReferenceV1(
        organization_id="acme-data",
        run_id="00000000-0000-0000-0000-000000000001",
        step_run_id="00000000-0000-0000-0000-000000000002",
        source_id="00000000-0000-0000-0000-000000000003",
        config_version_id="00000000-0000-0000-0000-000000000004",
        manifest_id="00000000-0000-0000-0000-000000000005",
        manifest_version=1,
        reference_id="00000000-0000-0000-0000-000000000006",
        asset_id="customers",
        session_id="00000000-0000-0000-0000-000000000007",
        root_reference_id=root_id,
        artifact=artifact,
        page_count=1,
        total_record_count=1,
        total_canonical_size_bytes=1024,
        first_page_sequence=1,
        last_page_sequence=1,
        source_observed_from="2026-11-02T00:00:00Z",
        source_observed_to="2026-11-02T00:00:01Z",
        terminal_checkpoint_reference_id="00000000-0000-0000-0000-000000000008",
        ordered_page_root_checksum=checksum,
    )
    resolve = RawEnvelopeCollectionResolveRequestV1(organization_id="acme-data", artifact=artifact)
    request = RawEnvelopeCollectionPageRequestV1(
        organization_id="acme-data",
        root_reference_id=root_id,
        root_checksum=checksum,
        max_pages=100,
    )
    batch = RawEnvelopeBatchReferenceV1.model_validate(
        json.loads((EXAMPLES / "raw-envelope-batch-reference-v1.json").read_text(encoding="utf-8"))
    )
    page = RawEnvelopeCollectionPageV1(
        organization_id="acme-data",
        root_reference_id=root_id,
        root_checksum=checksum,
        pages=(batch,),
    )
    contracts = {
        "raw-envelope-collection-reference-v1": reference,
        "raw-envelope-collection-resolve-request-v1": resolve,
        "raw-envelope-collection-page-request-v1": request,
        "raw-envelope-collection-page-v1": page,
    }
    for name, model in contracts.items():
        _write(CONTRACTS / f"{name}.schema.json", type(model).model_json_schema())
        _write(EXAMPLES / f"{name}.json", model.model_dump(mode="json"))


if __name__ == "__main__":
    main()
