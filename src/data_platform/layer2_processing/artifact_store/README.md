# Layer 2 shared publication & object store

`layer2_processing/artifact_store` is shared Layer 2 infrastructure, not a ninth business owner. Business modules
reach it only through injected ports and composition; they never call PostgreSQL or S3 directly for
content.

| Part | Purpose |
| --- | --- |
| `infrastructure/storage/object_store.py`, `http_s3.py` | provider-neutral object API and an S3-compatible client (AWS Signature V4) |
| `infrastructure/storage/local.py` | file object store for development/checkpoint profiles (rejected by the production-like profile); content root `DATA_PLATFORM_LAYER2_CONTENT_ROOT` |
| `infrastructure/encryption.py` | AES-256-GCM envelope encryption with a versioned key-encryption key and authenticated metadata |
| `infrastructure/module_content.py`, `object_document.py` | encrypted content adapters behind the M02, M03 and M04 content ports |
| `application/service.py` | encrypted artifact staging, durable commit, reference-only handoff and reads |
| `application/lifecycle.py` | artifact lifecycle and final-publication gates |
| `application/operations.py`, `backup.py` | reconciliation, retention, checksum-manifest backup and decrypt/read restore drill (`/layer2/operations/*`) |
| `application/dispatcher.py` | bounded, idempotent, reference-only handoff dispatcher |

PostgreSQL keeps only safe catalog/outbox metadata (`l2w4_0001`); content is encrypted in the object
store.

**Status.** The object store and encryption are used by the development runtime for M02-M05
content. The thesis M08 workflow publishes an M08 manifest of exact owner references (see
`quality_review/README.md`) and Layer 3 consumes it directly (pull, see
`docs/architecture/system-overview.md` section 6). The former V3 push publication port was
removed on 2026-12-01.
