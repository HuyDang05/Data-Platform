# ADR-L1-L2-003: Google Drive immutable file reader v2

- Status: Accepted for implementation
- Date: 2026-10-27
- Owners: L1-M03 publication lifecycle; L1-M02 Google Drive reader

## Decision

Keep the public v1 file reader unchanged and add a parallel file-specific v2 boundary. V2 requires
the exact tenant/source/config/manifest/reference/asset/adapter binding, provider file ID/version,
UTC modified time, MIME, size, MD5, optional etag, observation time and a SHA-256 binding digest.
Every open and chunk read resolves authoritative current and historical publication state inside
Layer 1. Missing authorization, modified time or checksum fails closed. L2-M03 accepts only v2.

The existing M01 v1 step command remains sufficient because it carries the exact identity tuple;
Layer 1 returns the typed manifest-bound attestation. No critical identity is hidden in a free-form
provenance map, and M03 never calls Google Drive or Layer 1 persistence directly.

## Compatibility

V1 contracts, fixtures and consumers remain unchanged. V2 has its own schema and public imports.
Changes to binding digest material, checksum semantics or current-state resolution require a new
major. The v1 window remains until all declared compatibility consumers retire; M03 never falls
back to v1.

## Consequences

Layer 1 must retain an authoritative historical file snapshot, request Drive `modifiedTime`, and
reauthorize each range. Production composition fails closed when the current-authorizer is absent.
Local fixtures cannot claim live Drive or CP-L2-01 acceptance.
