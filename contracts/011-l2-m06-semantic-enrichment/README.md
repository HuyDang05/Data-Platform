# L2-M06 Contract Drafts

These JSON Schema 2020-12 files are planning artefacts. They are strict
(`additionalProperties=false`) and machine-readable, but remain `DRAFT` until implemented, tested
and promoted by their owner.

| File | Primary owner | Purpose | Compatibility |
| --- | --- | --- | --- |
| `exact-input-evidence-v1.schema.json` | M01/M04/M05 owners; consumed by M06 | Exact role-bound input and evidence | Additive versions; V1 unchanged |
| `semantic-artifacts-v1.schema.json` | M06 | Typed artifacts, conflicts, confidence, disposition | New M06 V1 |
| `semantic-batch-reader-v1.schema.json` | M06 | Sealed batch/page/exact reader | New M06 V1 |
| `review-runtime-v1.schema.json` | M06/M08/M01 by message | Review intake/outcome/receipt and status | New; stale binding fails closed |

Ownership here does not authorize M06 to implement or write another module's state. Each
producer-owned DTO must ultimately live under that producer's versioned `public/` package with
producer/consumer compatibility tests.

Shared rules: lowercase SHA-256; explicit tenant and exact version; no `latest`; unknown fields and
unsupported majors rejected; RFC 3339 timestamps with offset; message bodies contain refs/checksums,
not source/model payloads or secrets; collection roots bind kind, count and ordered item checksums.

