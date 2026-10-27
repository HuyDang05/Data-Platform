# L1→L2 Google Drive immutable file reader v2 evidence — 2026-10-27

## Verdict

`LOCAL PRODUCER-CONSUMER VERIFIED / LIVE DRIVE PENDING`.

Layer 1 now owns `FileAssetReadRequestV2`, current/historical publication authorization, immutable
descriptor/handle/chunk values, required `modifiedTime` and MD5 evidence, bounded range reads and
cross-binding rejection. M03 consumes only that public v2 surface. File reader v1 remains readable
and its regression assertion passes; new M03 work is v2-only.

## Verification

- `tests/layer1/contract/test_file_asset_reader_v2.py`: 1 passed.
- `tests/layer2/contract/document_extraction/test_layer1_reader_compatibility.py`: 5 passed.
- Full repository gate: 696 passed, 3 skipped, coverage 85.78%.
- Verified cases: current authorization at open/read, revoke and metadata drift between chunks,
  missing immutable evidence, wrong binding/handle, size/checksum/version mismatch and v1 survival.
- Public contract parity is covered by `scripts/verify_contracts.py` and the v2 schema/examples.

## Limitations and non-claims

The gated live Drive suite skipped because reviewed Drive credentials/assets were not supplied.
Therefore provider API behavior, permissions, timeout/restart behavior and real post-manifest
mutation remain `LIVE PENDING`. This evidence does not promote a Layer 1 checkpoint or CP-L2-01.

