# CP-L2-00 contract bridge evidence — 2026-10-26

## Decision

**PASS — LOCAL CONTRACT/FIXTURE SCOPE.** The bridge is sufficient to begin Layer 2 foundation and
module specification work. It is not live-provider or production evidence.

## Baseline

- Branch: `main`
- Baseline commit: `979cdc522f2f632d01916d218ea42b75905cdb9b`
- Layer 1 remains release-candidate / `LAYER1_PENDING_COMPLETION`; CP03-v2 remains NOT PASS.
- Layer 2 business runtime remains absent.
- The pre-existing Constitution amendment and inaccessible untracked pytest directories were
  preserved; no migration or commit was created.

## Contract proof

- Active producer emits only `layer1.source-manifest.published.v1`.
- `EventEnvelopeV1` carries the required identity, version, time, producer, organization,
  aggregate, correlation and causation fields.
- `ManifestPublishedPayloadV1` embeds canonical `SourceManifestV1`, canonical
  `ConnectorReadReferenceV1` and reviewed `PublishedAssetV1` entries.
- Producer and future-consumer descriptors select the same secret-free JSON fixture.
- Outbox payload contains the envelope and no MongoDB records or Drive bytes.
- `M03EventEnvelopeV1` is only a deprecated import alias to the same class.
- The L5 handoff is retained as an explicit UI projection and is not an integration contract.

## Reader proof

- MongoDB: only the published `database.collection` can be selected; the response is
  `StructuredBatchV1` with deterministic batch identity, cursor/checkpoint, observation time,
  checksum and provenance.
- Google Drive: only reviewed PDF/DOCX/TXT file IDs can be selected; provider version,
  checksum/etag and downloadability are checked before returning an immutable descriptor and
  ranged byte chunk.
- Credentials resolve inside infrastructure using `credential_ref_id`; no raw credential is passed
  through event/domain/API/log fixtures.
- Organization/source/config/manifest/version/reference/adapter/asset mismatch, missing capability,
  inactive reference, provider drift, invalid cursor/range and unsupported data kind fail closed.

## Reproducible verification

| Command | Result |
| --- | --- |
| `.venv\\Scripts\\python.exe -m pytest --basetemp=.tmp/pytest-bridge-final-coverage -q` | 486 passed; branch coverage 85.13% |
| targeted bridge suite | 20 passed |
| `.venv\\Scripts\\python.exe scripts/verify_contracts.py` | PASS |
| `.venv\\Scripts\\python.exe scripts/check_architecture.py` | PASS |
| `.venv\\Scripts\\python.exe -m ruff check src tests scripts` | PASS |
| targeted Mypy over changed source | PASS |
| `npm test -- --run` | 10 files / 22 tests PASS |
| `npm run lint` | PASS |
| `npm run build` | PASS; non-blocking bundle-size warning |

The default pytest cache path remains inaccessible from this environment; verification used unique
`--basetemp` paths. This did not affect test results.

## Remaining external evidence

- Owner-run MongoDB Atlas document read with real credentials/network policy.
- Owner-run Google Drive PDF/DOCX/TXT byte read with production activation and workload identity.
- Runtime M01 inbox/dedupe persistence and worker composition, intentionally outside this batch.

These items block live acceptance and production claims, not the local CP-L2-00 contract gate.
