# Data Model: L3-M02 — Vector Index

This document defines M02-owned logical/physical targets for planning. Names may change in migrations,
but ownership, identity, checksum and visibility semantics are mandatory.

## 1. Ownership and database boundary

- Schema: `layer3_vector`.
- Migration lineage: `migrations/layer3/vector`; version table `alembic_version_l3_m02`.
- Roles: `l3_m02_migrator`, `l3_m02_writer`, `l3_m02_reader`; Layer 4 receives no base-table DML.
- M02 never joins or writes Layer 2, `layer3_curated` or `layer3_catalog` schemas.
- L3-M04 authority is represented by verified public command/reference tokens stored locally.

## 2. Common identity rules

Every owned row carries `organization_id`. Owner artifact identity is
`(organization_id, artifact_id, artifact_version, artifact_checksum)`. Same identity/version/checksum
is replay; same identity/version with another checksum is conflict. Owner data is immutable.

All SHA-256 values are lowercase hexadecimal. M02 retains owner checksums and separately computes
`L3-M02-VECTOR-ROOT-1` for materialized pages. No owner checksum is relabeled as another checksum kind.

## 3. Artifact, page and manifest anchors

### `vector_artifact_version`

- exact manifest/scope/group/producer and artifact identity/version/checksum;
- expected item/vector count, owner collection root and representation;
- lifecycle `MATERIALIZING`, `VERIFIED`, `FAILED_INTEGRITY`;
- accumulated verified count/root, created/verified timestamps and safe failure code.

Unique artifact identity/version. Only `CHUNK_SETS` and `EMBEDDING_SETS` from `L2-M07` are valid.

### `vector_page_receipt`

- artifact key, page key/number, owner page checksum;
- idempotency key/request checksum;
- accepted/inserted/unchanged/rejected counts;
- M02 item root/profile and committed timestamp;
- optional safe error code, never raw payload/vector/text.

Unique `(organization_id, artifact key, page_key)` and idempotency key. Receipt commits in the same
M02 transaction as page content.

### `manifest_binding`

Associates an artifact version with exact manifest ID/version/checksum, scope and group. It does not
claim currentness. Unique by organization + manifest + artifact version.

## 4. Chunk and citation

### `chunk_identity`

Stable owner chunk key under organization. It contains no text or current flag.

### `chunk_version`

- chunk identity/version and owning chunk-set artifact;
- asset/document ID, ordinal and source version references;
- masked UTF-8 text and exact M07 text checksum;
- document type, classification/sensitivity and access-policy reference;
- chunk policy, tokenizer, render/preprocessing/masking references;
- token/context counts, section path, content/embedding state;
- citation-map identity/version/checksum and source/evidence pointers;
- item checksum and M02 root input.

Text must come from the M07 post-mask reader. Pre-mask/unverified text is invalid. Unique owner
chunk/version; ordinal is unique inside chunk-set version.

### `chunk_citation_map`

Immutable JSON representation of ordered M07 code-point segments plus rendered length/checksum,
coverage and access binding. Segments are non-overlapping, within rendered length and bind source spans
for `SOURCE`/`MASK_TOKEN`. JSON is chosen because M02 returns the full map and does not query individual
segments; the exact owner shape/checksum is retained.

Indexes: exact chunk identity/version; organization + asset/document; organization + classification/
document type; chunk-set + ordinal.

## 5. Embedding profiles and vocabulary

### `embedding_profile`

- organization, profile ID/root, kind `DENSE` or `LEXICAL`, representation and owner version;
- model/provider/revision/digest for dense;
- tokenizer, analyzer, preprocessing, linearization and masking roots;
- dimension, dtype, distance/scoring metric and normalization;
- vocabulary root, corpus constants root, profile checksum;
- document count, average length, `k1`, `b` when lexical;
- source embedding-set artifact and verified status.

Profile roots are immutable and unique within organization. Dense accepted profile is 1024-D,
float32, cosine, L2-normalized. Lexical profile requires all pinned corpus fields.

### `vocabulary_term`

- profile/vocabulary root and original M07 zero-based `term_id`;
- owner token/representation and document frequency;
- term checksum and ordinal.

Unique `(organization_id, profile_root, term_id)` and `(profile_root, ordinal)`. M02 never creates a
new term. A sparsevec adapter maps to one-based `term_id + 1` only in derived storage.

## 6. Dense vectors

### `dense_vector_version`

- organization + chunk identity/version + profile root + artifact version;
- `embedding vector(1024)` in the PostgreSQL adapter;
- owner descriptor, row, vector, matrix/shard and collection checksums where supplied;
- row index, owner byte length/dtype and M02 canonical row checksum;
- finite/norm validation result and source payload reference audit fingerprint;
- artifact/manifest membership links.

Unique chunk/profile/artifact version. Values must be finite, exactly 1024 and match owner bytes/
checksums/profile. The source handle itself is not exposed to Layer 4.

Indexes:

- B-tree organization + profile + chunk/artifact;
- B-tree organization + asset/document/type/classification through selected chunk relation/projection;
- HNSW on dense embedding with cosine operator class as derived acceleration;
- exact path can disable index use for oracle runs.

## 7. Lexical vectors

### `lexical_vector_version`

- chunk/profile/artifact identity;
- owner vector checksum, collection root, nonzero count and dimension;
- optional derived `sparsevec` value when capability/nnz gates pass;
- M02 canonical row checksum.

### `lexical_term_weight`

- lexical vector key;
- original zero-based M07 term ID;
- finite BM25 weight and pair ordinal.

Unique vector + term ID. Terms must resolve in the exact vocabulary root; duplicate/out-of-range IDs,
NaN/Inf or profile mismatch fail the whole page. This table is the exact portable representation.
Lexical score is the dot product between prepared query weights and stored M07 weights. M02 does not
tokenize or calculate IDF.

If `sparsevec` is enabled, its value is derived from the same ordered term rows; term rows/checksums
remain the audit/fallback authority. No sparse approximate index is required for the 391-row fixture.

## 8. Membership and current projection

### `vector_membership`

Links chunk/vector/profile versions to exact manifest/scope with state `MATERIALIZED`, `CURRENT`,
`HISTORICAL` or `REVOKED`. Content is not duplicated per manifest.

### `current_scope_projection`

- organization + scope key;
- current manifest ID/version/checksum;
- M04 receipt ID/checksum;
- projection version and last visibility command;
- activated/revoked timestamp.

Only an M04 command with receipt state `COMPLETED`, expected prior head and projection CAS may change
this row and associated membership. Search also validates the request's M04-resolved current token.

Indexes: organization + scope/current manifest; manifest-to-membership; organization + current +
profile + chunk. Historical lookup requires explicit manifest identity and authorization.

## 9. Authorization and search projections

Public search never accepts raw SQL or an unprofiled query string. Dense request supplies exactly 1024
finite query values under the requested compatible profile. Lexical request supplies unique term IDs/
weights already prepared under the exact vocabulary/profile.

Search predicates include organization, visibility membership, profile and optional asset/document,
document type and classification. Filtering is not deferred to application-only post-processing.
Responses include chunk/artifact/manifest/profile, score/rank, classification and citation/evidence
pointers; they omit internal payload refs, base vectors unless explicitly authorized for validation,
secrets and unmasked text.

## 10. Root/canonicalization rules

`L3-M02-VECTOR-ROOT-1` uses UTF-8 canonical JSON with sorted object keys, preserved array order and
SHA-256. Page root binds:

1. organization, manifest/scope and group;
2. artifact identity/version/checksum and owner collection root;
3. profile/vocabulary/corpus roots;
4. page key/number and owner page checksum;
5. ordered tuples `(item_kind, stable_id, version, owner_checksum, materialized_checksum)`.

M07 collection-root algorithm/order must be versioned and proven by producer/consumer vectors before
M02 accepts a complete artifact.

## 11. State transitions

```text
REGISTERED -> MATERIALIZING -> VERIFIED
                    |              |
                    +-> FAILED_INTEGRITY

MATERIALIZED --M04 completed-head activation--> CURRENT
CURRENT --successor activation---------------> HISTORICAL
MATERIALIZED/CURRENT --revocation------------> REVOKED
```

- Partial pages are never current.
- Exact replay returns prior receipt/effect.
- Checksum conflict never overwrites.
- A lower/stale manifest or projection version cannot replace a newer current head.
- Historical content remains immutable and requires an authorized explicit pin.

## 12. Dense query modes

- `EXACT`: correctness oracle and mandatory fallback.
- `HNSW_STRICT_ITERATIVE`: only when pgvector ≥0.8 capability and CP04 parity/filter gate pass.
- `HNSW_BOUNDED_WITH_EXACT_FALLBACK`: older-capability candidate; if eligible top-k is incomplete or
  parity is not proven, execute exact.

Mode/settings are configuration/evidence, not caller-controlled bypasses. HNSW parameters are chosen
from CP04 benchmark evidence, not hard-coded in this design.

## 13. Migration sequence

1. Probe extension/version/privileges without claiming capability.
2. Create schema, independent version table and migrator/writer/reader roles.
3. Create artifact/page/manifest/membership/current anchors.
4. Create chunks/citations, profiles/vocabulary, dense and lexical term tables.
5. Add constraints and minimal B-tree indexes; load deterministic fixtures.
6. Add `vector(1024)` and cosine exact queries; then HNSW in a forward revision.
7. Add optional `sparsevec` projection only after extversion/nnz probe.
8. Validate grants, fresh/repeated migration, rollback-by-forward-fix and CP04 plans.

No downgrade drops history. Capability failure keeps M02 blocked or on an exact/term fallback.
