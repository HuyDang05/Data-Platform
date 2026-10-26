# ADR-L1-L2-001: Canonical Layer 1 to Layer 2 contract bridge

- Status: Accepted for local contract integration
- Date: 2026-10-26
- Owners: L1-M03 event/reference lifecycle; L1-M02 asset-read adapters

## Context

Layer 1 had two competing publication representations. The reviewed contract named
`layer1.source-manifest.published.v1`, while the management runtime emitted
`Layer1ManifestPublishedV1` with a UI-oriented handoff projection. The projection did not carry the
canonical `SourceManifestV1` and `ConnectorReadReferenceV1`, and the existing reader SDK validated
reader state without reading MongoDB documents or Google Drive bytes.

## Decision

1. `layer1.source-manifest.published.v1` is the only publication event emitted by active code.
2. `EventEnvelopeV1` is the canonical envelope. `M03EventEnvelopeV1` remains only as a deprecated
   Python import alias to the same class until the next public-package major release.
3. `ManifestPublishedPayloadV1` embeds the existing `SourceManifestV1` and
   `ConnectorReadReferenceV1` plus reviewed `PublishedAssetV1` entries.
4. `READ_PUBLISHED_ASSET` authorizes business-content reads. `READ_METADATA` cannot satisfy the
   asset-read guard.
5. `AssetReadRequestV1`, `StructuredBatchV1`, `ImmutableFileDescriptorV1`, `FileReadHandleV1` and
   `FileByteChunkV1` form the public v1 read boundary.
6. MongoDB reads only the published `database.collection`; Drive reads only the published file ID
   and PDF/DOCX/TXT MIME types after provider version/checksum/etag verification.
7. Credentials resolve inside infrastructure from `credential_ref_id`; events and public responses
   never contain credential material.
8. The L5 handoff remains a UI read model, not a public integration contract or outbox payload.

## Compatibility

The legacy runtime event name was never a registry baseline and is removed without dual publish.
Persisted historical rows, if any, are not rewritten; Layer 2 must not consume them. No database
migration is required because event type and payload use existing text/JSON columns.

The management UI keeps its current handoff fields. The manifest row now stores canonical
`SourceManifestV1`; the management projection explicitly adapts it for UI reads.

## Consequences

Layer 2 can deserialize one versioned envelope and call one public reader boundary without Layer 1
internals. Duplicate delivery is keyed by `event_id`; this batch does not implement M01 orchestration
or inbox persistence. Live Atlas/Drive credentials were unavailable, so evidence is local and does
not promote Layer 1 CP03-v2 or production readiness.
