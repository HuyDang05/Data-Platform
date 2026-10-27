# L1→L2 MongoDB structured-reader evidence

Recorded: 2026-10-27 (the filename is retained from the planned task ledger).  
Commit: `17ecb7cc1e6b7d85855d2999cce17ee4746e655a` on branch `main`; working tree dirty
with the uncommitted L2-M02 batch.

## Proven locally

- Layer 1 owns `StructuredAssetReadRequestV2` and `StructuredBatchV2`; Drive/file reads remain v1.
- MongoDB reads use simple-collation `_id` keyset traversal, raw BSON, count/raw-byte bounds and a
  source observation.
- The opaque cursor binds organization/source/config/manifest/reference/asset/adapter/provider,
  read-policy, ordering and observation mode, and rejects corrupt or cross-binding cursors.
- `CurrentPublishedAssetAuthorization` re-resolves owner state and applies
  `READ_PUBLISHED_ASSET`, expiry/revocation and exact published-scope checks before provider I/O.
- Credentials are resolved inside the Layer 1 adapter. Public contracts, events and logs carry no
  connection URI or raw secret.
- The Layer 2 adapter imports only `data_platform.layer1.contracts.v1`.

Verification: contract drift PASS; architecture PASS; repository suite 608 passed, 1 gated Atlas
skip. Schema SHA-256:
`E6C40A4AAEF08E42113ECC09E0F47919802A7A76DB97B1813F1C1A6B7F2D8E21`.

## Compatibility decision

`StructuredBatchV1` remains readable for existing callers but is deprecated for new M02 reads.
V2 is a separate owner-versioned breaking boundary; the existing Drive descriptor/handle/chunk v1
is unchanged. No L5 management read model is replaced.

## Not proven

The live Atlas gate was disabled and no approved Atlas fixture/credentials were supplied. Exact
Atlas collection permission, controlled mutation behavior, live revoke-between-pages, provider
timeout and restart-resume remain pending. No Layer 1 checkpoint is promoted by this evidence.
