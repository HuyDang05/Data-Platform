# ADR-L1-L2-002: MongoDB structured reader v2

**Status:** Accepted for implementation  
**Date:** 2026-10-26  
**Owner:** Layer 1 connector adapters

## Decision

MongoDB business-content reads use `StructuredAssetReadRequestV2` and
`StructuredBatchV2`. This is a breaking major beside the retained v1 file-read
surface. M02 must reject the legacy offset cursor and `StructuredBatchV1`.

V2 uses `_id` ascending keyset pagination under simple collation, an opaque
scope-bound cursor, simultaneous record/raw-BSON byte bounds, exact raw BSON
records, provider observation metadata, and current reference authorization on
every call. Filter is `{}` and projection is the complete document.

## Compatibility

- Drive byte reads remain v1 and are unaffected.
- Existing v1 structured reads are deprecated compatibility behavior and are
  not accepted by L2-M02.
- Cursor, checksum, raw BSON representation, ordering or binding changes need
  a new major.
- Layer 1 remains the authorization owner. M02 must not query Layer 1 state.

## Consequences

The producer must resolve the current reference and published asset before
opening MongoDB. A revoked, expired, wrong-scope or changed adapter binding
fails closed. An incomplete or oversized page produces no batch. Provider
credentials remain inside the Layer 1 infrastructure adapter.
