# Data Model — L2-M04 Data Cleaning & Normalization

## Principles and canonical identities

- Every entity is tenant-bound and M04-owned; no cross-module foreign key/write.
- Upstream evidence is referenced immutably, never modified or copied into operational metadata.
- Semantic identities exclude execution time, worker, attempt and delivery order.
- Unit content stays private until terminal root seal.

All identities use domain-separated SHA-256 over `L2-M04-CANONICAL-JSON-V1`.

| Identity | Canonical material |
| --- | --- |
| `input_binding_digest` | tenant + upstream owner/reference/version/checksum + source/manifest/asset + input kind |
| `policy_binding_digest` | normalization/mapping IDs, versions, checksums + dependency/data versions + limits |
| `semantic_effect_key` | input binding + policy binding + output kind |
| `normalized_field_id` | output identity + canonical path + state/value kind |
| `transformation_event_id` | field + rule/version + before/after checksums + deterministic ordinal |
| `observation_id` | input + policy + code + source path/element + type/state signatures |
| `lineage_root` | canonical source/field nodes + ordered event/derivation edges |
| `unit_receipt_id` | effect + upstream position + ordered field/event/observation checksums |
| `output_id` | effect + canonical output header + ordered normalized field/element checksums |
| `root_checksum` | sealed output + unit chain + lineage root + observation root |

## Public values

### NormalizationInputBindingV1

Discriminator `RAW_ENVELOPE_BATCH|DOCUMENT_EXTRACTION_BATCH`; generic artifact identity from M01;
owner-resolved typed reference; exact organization/source/config/manifest/reference/asset;
upstream checksum; for documents, document version and citation/parser lineage root.

### FieldStateV1 and NormalizedValueV1

States are `VALID|MISSING|EXPLICIT_NULL|EMPTY|UNKNOWN|INVALID|REDACTED`. Only `VALID` carries a
normalized value. `EMPTY` carries subtype, not an invented value. Values are discriminated:
`TEXT`, `BOOLEAN`, `INTEGER`, `DECIMAL`, temporal types, `EMAIL`, `PHONE`, `CUSTOMER_CODE`, `MONEY`,
`QUANTITY`, `ENUM`, `ARRAY`, `OBJECT`. Decimal coefficients are strings; floats are forbidden.

### RawEvidenceReferenceV1

Upstream artifact/checksum, record/document/element identity, source path or citation locator,
typed-value checksum and optional bounded content-store reference. No raw body appears in logs,
events, observations or M01 messages.

### NormalizedFieldV1

Output/field ID; canonical path; state; optional typed value; raw evidence; mapping rule; reason;
ordered event IDs; observation IDs; contributor IDs for derived fields; field checksum.

### NormalizedRecordV1 / NormalizedArtifactV1

Common: tenant/run/step, input/policy bindings, output ID/version, completeness, ordered fields,
lineage/observation roots and output checksum. Record adds source record/provider identity. Artifact
adds exact M03 document version, ordered elements, hierarchy, reading order and immutable citations.

## Policies

### NormalizationPolicyVersion

Immutable policy ID/version/checksum, compatibility ranges, text/identifier/temporal/numeric modes,
dependency/data versions, limits, review policy, duplicate mode, activation/predecessor and audit.

### MappingPolicyVersion / MappingRule

Immutable source/input scope; exact source paths/elements; canonical target path; output type;
state-token mappings; enum map; ordered transformation rules; derived contributor paths; required/
optional behavior; unknown/drift action. Published versions never mutate.

## Persisted entities

| Entity / table prefix | Key fields and invariant |
| --- | --- |
| `m04_command_inbox` | tenant+command, digest/effect/session, delivery count, immutable first outcome |
| `m04_sessions` | tenant session/effect, input+policy digests, state, fence/revision/deadline/checkpoint |
| `m04_policy_versions` | append-only normalization/mapping metadata and checksums; no mutable rules |
| `m04_input_receipts` | resolved typed reference, checksum, counts/cursor and verification state |
| `m04_unit_receipts` | upstream position, content key/checksum/counts, roots, predecessor, state |
| `m04_field_index` | output/field/path/state/type/checksum/evidence/event offsets; no value body |
| `m04_transformation_events` | safe IDs/rule/before-after checksums/ordinal; no raw value |
| `m04_lineage_edges` | deterministic acyclic source→event→field edges and contributor order |
| `m04_validation_observations` | safe code/severity/review/path/type/state/count, correlation |
| `m04_duplicate_groups` | source-scoped policy key/group/member identities; annotation only |
| `m04_checkpoints` | immutable predecessor, typed input/policy binding, position and last receipt/root |
| `m04_outputs` | append-only record/artifact headers, counts, roots, predecessor output and seal time |
| `m04_batch_receipts` | public artifact/ref, complete root, terminal checkpoint, content manifest |
| `m04_status_outbox` | body-free M01 status state/claim/ack scheduling |
| `m04_content_staging` | class/key/checksum/size/receipt/cleanup eligibility only |

## Session and checkpoint state

```text
RECEIVED -> RESOLVING_INPUT
RESOLVING_INPUT -> NORMALIZING | QUARANTINED | FAILED
NORMALIZING -> NORMALIZING | SEALING | REVIEW_REQUIRED | RETRY_WAIT | FAILED
REVIEW_REQUIRED -> SEALING | FAILED
SEALING -> SUCCEEDED | RETRY_WAIT | FAILED
RETRY_WAIT -> RESOLVING_INPUT | NORMALIZING | SEALING | FAILED
SUCCEEDED | FAILED | QUARANTINED -> terminal
```

Only current fence/revision mutates session. Success requires sealed complete output, lineage and
observation roots, terminal checkpoint and status outbox in one metadata transaction. Same-effect
terminal redelivery returns prior receipt. New-policy replay starts a new effect with predecessor.

Checkpoint positions:

- `RECORD`: typed upstream batch ID/checksum + next zero-based record ordinal.
- `DOCUMENT`: M03 page cursor digest + next one-based reading order/document version.
- `TERMINAL`: sealed batch/output/root IDs and preceding unit chain.

## Commit, retention and rollback

Stage content → verify checksum/bounds → atomically insert unit/index/events/observations/checkpoint
and advance session → at EOF verify canonical roots → atomically insert outputs/batch/terminal
checkpoint/outbox. Orphan staged content is never public and cleanup is reference-safe.

`l2m04_0001_cleaning_normalization` follows `l2m03_0001`, creates only `m04_*`, and must pass empty,
prior-head and repeated upgrades. Dedupe, policy, output, lineage and checkpoint history outlive the
replay/audit window. Rollback disables work and corrects forward; no destructive downgrade.

