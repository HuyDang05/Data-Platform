# L3-M02 Contract Design

All schemas are **DRAFT** planning artifacts. They become executable only after strict public DTOs,
registry entries and producer/consumer tests exist. Local schema validation does not promote CP04.

| Schema | Owner → consumer | Purpose |
| --- | --- | --- |
| `m07-materialization-reader-v2.schema.json` | L2-M07 → Layer 3 composition/M02 | Exact chunk, post-mask payload, embedding-set/profile/vocabulary/row boundary |
| `vector-write-v1.schema.json` | L3-M02 → Layer 3 composition | Bounded idempotent materialization page/result |
| `vector-search-v1.schema.json` | L3-M02 → Layer 4 | Authorized independent dense or lexical top-k |
| `vector-visibility-v1.schema.json` | L3-M04 → L3-M02 | Activate/revoke local current projection after completed receipt/head |

## Compatibility

- Unknown major/schema versions fail closed; public envelopes reject unspecified properties.
- New required fields, changed identity/root/scoring/visibility semantics or weaker authorization require
  a new major and migration/dual-consumer decision.
- M07 V1 is unchanged. V2 is separate because opening content bytes, embedding-set paging and lexical
  profile/vocabulary exposure are new semantics.
- M02 contracts carry processed values/references only; raw source files/Mongo bodies, pre-mask text,
  credentials and provider secrets are forbidden.
- Layer 4 never sends raw query text to M02. It sends a dense vector or lexical term weights prepared
  under the exact compatible profile and owns any RRF composition.

## Root profiles

M02 V1 uses `L3-M02-VECTOR-ROOT-1`: canonical UTF-8 JSON, sorted object keys, preserved arrays,
lowercase SHA-256. The page root binds tenant, manifest/artifact/profile/collection roots, page key and
ordered item identities/versions/owner checksums. Owner M07 checksums remain separately recorded.

M07 V2 must publish its own versioned collection-root ordering test vectors. M02 cannot infer or
replace collection-root semantics from private runtime code.

## Blocking gates

- CP00: real PostgreSQL/pgvector version/type/index/role probes.
- CP01: M07 V2 producer contract and M08 exact manifest route/version evidence.
- CP02: M04 registry/reference/checkpoint/receipt/current authority.
- CP03: preceding Layer 3 dependency evidence required by the Layer 3 process.
- CP04: M02 implementation plus 391-chunk/26-query, security, replay, parity and p95 evidence.
