# Baseline analysis — L2-M07 Chunking & Embedding

## Baseline identity

- Repository: `HuyDang05/Data-Platform`
- D2 baseline: `2fd0fd202f44946cb2a4cd0dc6867306e5b13108`
- Current checkout: `4c5a66bc0a59fcf9e54faf3f2a8ed9906358da4b`
- Current subject: `feat: implement L2-M06 semantic enrichment`
- Branch: `main`
- Delta: current checkout is one commit ahead of D2 baseline and contains M06 implementation;
  M07 remains a skeleton. No checkout/reset was performed.

`IMPLEMENTED` means executable behavior exists, not production acceptance. `SKELETON` means only
package/name/placeholder. `MISSING` means no required surface exists. `CHANGED_SINCE_BASELINE`
identifies implementation after D2 commit. Verification is independently `VERIFIED`, `UNVERIFIED`
or `BLOCKED`.

## Inventory with file/symbol evidence

| Area | Baseline classification | Verification | Evidence | Consequence |
| --- | --- | --- | --- | --- |
| M07 package | SKELETON | UNVERIFIED | `src/data_platform/layer2/chunking_embedding/README.md`; empty domain/application/ports/public/infrastructure | No M07 behavior/contracts exist |
| M07 runtime capability | SKELETON | UNVERIFIED | `processing_workflow/public/v1/steps.py::CHUNK_AND_EMBED` | Operation name is not implementation |
| Composition/bootstrap | MISSING M07 executor | UNVERIFIED | `src/data_platform/bootstrap.py` reports `L2-M07: NOT_IMPLEMENTED` | Later plan must compose behind capability gate |
| Layer 5 capability | SKELETON status | UNVERIFIED | `layer5/management_gateway/layer2_runtime.py` reports `NOT_IMPLEMENTED` | No safe chunk preview/reader yet |
| M04 exact reader/evidence | IMPLEMENTED, CHANGED_SINCE_BASELINE consumer readiness | LOCAL VERIFIED for existing consumers | `cleaning_normalization/public/v2/reader.py`, `outputs.py`, `evidence.py` include L2-M07 consumer | Must verify hierarchy/source-map sufficiency for M07 |
| M06 accepted semantic reader | IMPLEMENTED, CHANGED_SINCE_BASELINE | LOCAL CONTRACT+DETERMINISTIC VERIFIED | `semantic_enrichment/public/v1/batches.py`, `reader.py`; M07 consumer fixture | Enables optional semantic mode only; not final-published data |
| M06→M07 guard | IMPLEMENTED protocol fixture | LOCAL VERIFIED | `tests/layer2/fixtures/semantic_enrichment/m07_protocol_consumer.py` enforces `ACCEPTED_ONLY` | Preserve; M07 owner reader still missing |
| M01 command V1 | IMPLEMENTED | LOCAL VERIFIED | `processing_workflow/public/v1/steps.py` | Insufficient for generation/role/fence semantics |
| M01 command V2 | IMPLEMENTED, CHANGED_SINCE_BASELINE | LOCAL M06 VERIFIED | `processing_workflow/public/v2/steps.py::ProcessingStepCommandV2` | M07 must validate fit/profile-aware routing |
| Current DAG | IMPLEMENTED/INSUFFICIENT | UNVERIFIED for M07 profile modes | `processing_workflow/domain/snapshots.py` creates embedding after M04 | Needs optional M06 edge for semantic mode/rework |
| M08 review contract | IMPLEMENTED protocol only | LOCAL PROTOCOL VERIFIED; runtime BLOCKED | `quality_review/public/v1/review.py`; package README/skeleton | M07 can specify intake, not claim final gate |
| Artifact staging V2 | IMPLEMENTED | LOCAL producer-storage verified | publication V2 contracts/service and registry | Intermediate durability only, no vector store/final publish |
| Final M08 publication | MISSING | BLOCKED | registry/checkpoints list M07/M08 pending | M07 cannot publish or complete run final mode |
| M07 persistence/migration/tests | MISSING | BLOCKED | no `m07_*` migration, model, service or M07 test suite | PLAN/IMPLEMENT work only |

## Documentation drift

1. The Constitution paragraph saying Layer 2 is not implemented reflects the original reset; the
   current source has M01–M06 waves. Module-first/contract/evidence rules remain authoritative.
2. D1 BR03’s simplified chunk identity and AC03’s “only affected chunk set changes” are superseded
   by D2 section 5.5: separate reusable `chunk_key` from exact-version `artifact_id`, and compute the
   affected section/access partition plus overlap/dependency neighbors.
3. D1 cache formula `input_hash + profile` is narrowed by D2 to also bind organization, access
   partition and masking policy. D2 governs to prevent cross-tenant/ACL leakage.
4. D1 `GENERATED→VALIDATED→EMBEDDING_QUEUED...` is represented as two independent state axes per D2;
   this preserves valid chunks whose embedding is blocked/failed.
5. Existing high-level dependency graph shows M04→M07. D2 adds conditional accepted M06→M07 for
   `SEMANTIC_TEXT`; normal document text remains independent of M06.

## Dependency / delta register

| ID | Owner → consumer | Current contract | Required change/version | Compatibility impact | Gate/blocker |
| --- | --- | --- | --- | --- | --- |
| D07-01 | M04→M07 | V2 exact pages/evidence exist | Prove/expose ordered hierarchy, source maps and exact locator granularity for M07 | Additive; V1 unchanged | Citation/structure acceptance blocked if insufficient |
| D07-02 | M01→M07 | V1 + V2 used by M06 | Bind M07 roles, profile roots, generation/fence; conditional M04/M06 DAG and affected rework | Capability-gated V2 | Semantic/rework workflow blocked |
| D07-03 | M06→M07 | Semantic V1 accepted-only reader exists | Producer/consumer fixtures for exact accepted/human-reviewed semantic pages and ACL change | Additive V1 usage | `SEMANTIC_TEXT` disabled until verified |
| D07-04 | M07→M08 | M08 review protocol candidate | Add M07 chunk/embed review requirement, counts, required/optional and rework invalidation | Additive candidate | Review/final gate blocked |
| D07-05 | M07→artifact seam | Generic staging V2 exists | Authorized encrypted vector payload/shard staging with exact receipts/checksums | Additive; no Layer 3 schema | Vector durability acceptance blocked |
| D07-06 | M08→M01/L5 | Final V3/runtime absent | Final manifest/receipt/completion using M07 refs, never vector/body | New public version | Final publication and run completion blocked |
| D07-07 | M07→L5 | Capability status only | Safe chunk/citation/profile/state readers; no body/vector in status/event | Additive public reader | Preview remains unavailable |

## Resolved conflicts and remaining gates

Resolved by D2/spec: M07 has separate content/embedding state; `chunk_key` differs from
`artifact_id`; `DOCUMENT_TEXT` is default; semantic mode is accepted-only; exact prepared-token
count replaces character heuristic; cache is tenant/access/masking scoped; real-model bitwise
cross-hardware equality is not promised; M08 alone publishes.

Remaining items are dependency or operator-configuration gates, not clarification questions:
pinned local model/tokenizer artifacts/digests/dimension/limits, access/masking profile, optional
external allowlist/identity, record serialization assignment and real-model evaluation profile.
Missing values fail closed. M07 implementation, tests, real-model smoke, M08 runtime and real Layer 3
remain `UNVERIFIED/BLOCKED` and no checkpoint status is changed.
