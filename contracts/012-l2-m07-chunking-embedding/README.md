# L2-M07 contract drafts

Các JSON Schema 2020-12 trong thư mục này là design artifacts strict
(`additionalProperties=false`). Chúng vẫn là `DRAFT/PROPOSED` cho tới khi owner triển khai,
producer/consumer tests pass và registry được promote bằng evidence.

| File | Primary owner | Purpose | Compatibility |
| --- | --- | --- | --- |
| `chunk-citation-v1.schema.json` | M07 | Policy, chunk/span/citation/link/set contracts | New M07 V1 |
| `embedding-vector-v1.schema.json` | M07 | Profile, result, descriptor and vector-shard metadata | New M07 V1 |
| `reader-events-v1.schema.json` | M07 | Exact readers/pages and sealed ref-only events | New M07 V1 |
| `runtime-bridges-v1.schema.json` | M01/M04/M06/M08/artifact seam by message | Upstream input, review and staging handoff | Additive owner versions; predecessors unchanged |

Ownership in this folder does not authorize M07 to implement/write another module's state. A
producer-owned shape ultimately lives under that producer's `public/` package with compatibility
fixtures.

Shared rules:

- Lowercase SHA-256, exact version/checksum and organization scope; no `latest`.
- Unknown properties and unsupported major versions are rejected.
- UTC RFC 3339 timestamps; UUID for run/step/session/request IDs.
- Large content/vector/evidence stays behind authorized immutable references.
- `TEST_FAKE`, `READY`, `COMMITTED` and `PUBLISHED` remain distinct meanings.
- Examples are added with implementation fixtures; these schemas are not execution evidence.
