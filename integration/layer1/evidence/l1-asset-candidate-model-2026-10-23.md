# Layer 1 provider-aware asset and candidate evidence — 2026-10-23

Status: **AUTOMATED PASS; LIVE GOOGLE DRIVE `PENDING_EXTERNAL`; PUBLICATION NOT COMPLETE**.

## Implemented contract

- Drive normalization is `drive/root -> folder -> file`; folder is a non-publishable container and
  file identity uses the provider ID. Names and paths are display metadata only.
- MongoDB remains `database -> collection -> index` and exposes declared technical metadata only.
  No document, sample, file body, media, export or download is read.
- `asset-eligibility-v1` maps PDF/DOCX/TXT to `ELIGIBLE`, unknown or missing confirmable MIME and
  shortcuts to `NEEDS_REVIEW`, and Google-native docs, images, CSV/spreadsheets, database dumps and
  unsupported types to `OUT_OF_SCOPE`. No decision is inferred from a filename extension.
- Trashed Drive items are excluded and counted in discovery metrics.
- Candidate structure is canonical before SHA-256 calculation and is bound to immutable source,
  configuration, discovery run and exact adapter identity. It includes technical metadata,
  eligibility/reason, fact origin, per-item provenance, policy version and creation time.
- The latest durable candidate is used to classify `INITIAL`, `NO_CHANGE`, `CONFIG_ONLY`,
  `NON_BREAKING` or `BREAKING`. Cancelled, expired, partial and invalid discoveries write none.
- Inline candidate data is durable through the existing M03 SQL artefact repository. Payloads over
  the current 10 MiB boundary fail with `L1-CANDIDATE-STORAGE-LIMIT`; they are not kept only in
  process memory or silently dropped.

## Sanitized candidate example

```json
{
  "candidate_id": "00000000-0000-4000-8000-000000000101",
  "source_id": "00000000-0000-4000-8000-000000000001",
  "config_version_id": "00000000-0000-4000-8000-000000000002",
  "discovery_run_id": "00000000-0000-4000-8000-000000000003",
  "change_type": "INITIAL",
  "policy_version": "asset-eligibility-v1",
  "fingerprint": "sha256:7e1c...sanitized",
  "created_at": "2026-10-23T08:00:00Z",
  "provenance": {
    "connector_key": "google-drive",
    "adapter": {
      "key": "google-drive-metadata",
      "version": "1.0.0",
      "checksum": "sha256:adapter-sanitized"
    },
    "config_hash": "sha256:config-sanitized",
    "fact_origin": "DISCOVERED",
    "metrics": {"trashed_items_excluded": 1}
  },
  "items": [
    {
      "kind": "folder",
      "identity": "gdrive://my-drive/folder-001",
      "parent": "gdrive://drive/root",
      "publishable_asset": false,
      "eligibility_state": "OUT_OF_SCOPE",
      "eligibility_reason": "container-node"
    },
    {
      "kind": "file",
      "identity": "gdrive://my-drive/file-001",
      "parent": "gdrive://my-drive/folder-001",
      "technical_metadata": {"mime_type": "application/pdf", "name": "design.pdf"},
      "publishable_asset": true,
      "eligibility_state": "ELIGIBLE",
      "eligibility_reason": "supported-document-mime",
      "fact_origin": "DISCOVERED"
    }
  ]
}
```

All identifiers and checksums above are synthetic. No credential or provider content is present.

## Verification

- Provider eligibility uses table-driven unit cases, including missing/unknown MIME, shortcuts,
  Google-native types, images and structured/out-of-scope formats.
- Runtime tests cover stable identity, folder/file mapping, canonical ordering/checksum, all five
  diff classes, invalid-run atomicity, restart persistence, storage overflow and forbidden
  content/credential fields.
- Google Drive adapter tests cover trashed-item metrics and metadata-only traversal.
- MongoDB regression asserts database/collection/index metadata without document reads.
- `.venv\\Scripts\\python.exe -m pytest --no-cov --basetemp=build/pytest-full-assets-final -q`:
  **441 passed**, with two dependency deprecations and one non-functional pytest-cache permission
  warning.
- `.venv\\Scripts\\python.exe -m ruff check .`: PASS.
- `.venv\\Scripts\\python.exe -m mypy`: PASS across **465 source files**.

## Remaining checkpoints

- A user-owned Google Drive live validation/discovery/restart run remains `PENDING_EXTERNAL`.
- Google Drive remains development-gated/BETA and production-unavailable by default.
- A durable external artefact backend for candidate structures above 10 MiB is not implemented;
  the boundary fails explicitly today.
- The last repository-wide coverage run remains below the configured release gate (80.89% versus
  85%); this work does not relabel that gate as passing.
- No manifest publication or Layer 2 delivery was performed; CP03-v2 remains NOT PASS.
