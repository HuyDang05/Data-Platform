# L1-M02 Wave A adapter evidence — 2026-10-16

Status: PARTIAL / BETA / NOT AVAILABLE.

Implemented one shared Wave A adapter boundary for MongoDB, S3-compatible and Google Drive with
metadata-only methods, pagination cursors, normalized credential/timeout/rate-limit failures and
resource cleanup. Executable protocol-emulator evidence:

`python -m pytest tests/layer1/unit/connector_adapters/test_wave_a_adapters.py tests/layer1/integration/connector_adapters/test_wave_a_provider_boundaries.py -q --no-cov`

Result: 5 passed. The complete Python suite executed 340 passing tests, but repository coverage was
81.05% against an 85% gate. No live MongoDB, MinIO/S3 or Google Drive credentials were available;
no skipped live test is counted as PASS. The canonical catalog therefore reports the three adapters
as BETA and VIEW-only.

Provider setup: inject a least-privilege metadata client through the documented protocol; Mongo may
run only ping/hello/listCollections/listIndexes, S3 only HeadBucket/ListObjectsV2, and Drive only
files.list with the fixed field mask. Credential values remain in the server resolver.

Rollback: remove the Wave A binding from composition and set the catalog definition back to
NOT_IMPLEMENTED. No provider data or secret migration is required.

