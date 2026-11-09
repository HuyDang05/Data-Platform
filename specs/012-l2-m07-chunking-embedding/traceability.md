# Traceability — L2-M07 Chunking & Embedding

**Status**: Local implementation and deterministic/security/contract verification complete;
real-model and live infrastructure gates remain blocked  
**Sources**: D1 “Thiết kế chi tiết Layer 2”, D2 “Thiết kế chi tiết module 6, 7, 8 cho layer 2”  
**Code baseline declared by D2**: `2fd0fd202f44946cb2a4cd0dc6867306e5b13108`

## D1 BR/AC mapping

| Source | Spec requirement/scenario | Proposed test | Dependency/owner | Coverage |
| --- | --- | --- | --- | --- |
| L2-M07-BR01 / L2-M07-AC02 | BR01, INV-02/03, US-02.1 | T07-02 | M07 policy/tokenizer | SPECIFIED / NOT_RUN |
| L2-M07-BR02 / L2-M07-AC01 | BR02, US-01 | T07-01 | M04 structure + M07 | SPECIFIED / NOT_RUN |
| L2-M07-BR03 / L2-M07-AC02, L2-M07-AC03 | BR03, US-02 | T07-02/03 | M04 exact source + M07 | SPECIFIED / NOT_RUN |
| L2-M07-BR04 / L2-M07-AC10 | BR04, INV-04, US-03.2/3 | T07-10/11 | M03/M04 evidence | SPECIFIED / DEPENDENCY_GATE |
| L2-M07-BR05 / L2-M07-AC01, L2-M07-AC03 | BR05, INV-03, US-01/02 | T07-01/03 | M07 | SPECIFIED / NOT_RUN |
| L2-M07-BR06 / L2-M07-AC05 | BR06, INV-06, US-04/05 | T07-05/13 | access owner + M07 | SPECIFIED / NOT_RUN |
| L2-M07-BR07 / L2-M07-AC05 | BR07, security model | T07-05/11/13 | masking/access/profile | SPECIFIED / CONFIG_GATE |
| L2-M07-BR08 / L2-M07-AC06, L2-M07-AC07, L2-M07-AC10 | BR08, INV-08/09 | T07-06/07/10/12/14 | profile/model operator | SPECIFIED / CONFIG_GATE |
| L2-M07-BR09 / L2-M07-AC07, L2-M07-AC08 | BR09, INV-06/07/11, US-05 | T07-07/08/13 | provider/cache/M07 | SPECIFIED / NOT_RUN |
| L2-M07-BR10 / L2-M07-AC09 | BR10, INV-05, US-06.1 | T07-09/15 | M07 policy | SPECIFIED / NOT_RUN |
| L2-M07-BR11 / L2-M07-AC04 | BR11, US-03.1 | T07-04/15 | M03/M04 table map | SPECIFIED / DEPENDENCY_GATE |
| L2-M07-BR12 / L2-M07-AC03 | BR12, US-02.2/3 | T07-03 | retention/M08 + M07 | SPECIFIED / NOT_RUN |
| L2-M07-BR13 | BR13, scope/NFR | T07 metrics assertions | Layer 4 later | SPECIFIED / DEFERRED_RETRIEVAL |

Coverage: **13/13 BR** and **10/10 AC** mapped. D2 section 5.5 clarification governs BR03/AC03:
affected partitions may be wider than one chunk; reusable `chunk_key` is distinct from exact-version
`artifact_id`.

## D2 T07 scenarios

| Test | Required assertion | Spec location | Status |
| --- | --- | --- | --- |
| T07-01 | condition/exception together ≤700; otherwise dependency/incomplete context | US-01, BR02 | PROPOSED |
| T07-02 | identical exact inputs produce identical order/key/text/hash | US-02.1, INV-09 | PROPOSED |
| T07-03 | affected partition/neighbors recompute; new-version citations exact | US-02.2/3 | PROPOSED |
| T07-04 | repeated header is context, not duplicate primary fact | US-03.1, BR11 | PROPOSED |
| T07-05 | no outbound unmasked/unauthorized call; no cross-org leak | US-04.1 | PROPOSED |
| T07-06 | wrong dimension fails whole response and prevents commit | US-04.2, INV-07/08 | PROPOSED |
| T07-07 | valid cache hit; corrupt entry quarantine→miss | US-05.1, INV-06 | PROPOSED |
| T07-08 | stable-ID partial retry; duplicate/unknown IDs fail envelope | US-05.2, INV-07 | PROPOSED |
| T07-09 | low-value skip has reason, no zero vector; short condition retained | US-06.1, BR10 | PROPOSED |
| T07-10 | full source→policy/profile→checkpoint lineage | US-03.3/06.3 | PROPOSED |
| T07-11 | Unicode/emoji/combining offsets; generated spans not evidence | US-03.2, INV-04 | PROPOSED |
| T07-12 | NaN/Infinity/zero norm/model drift rejected; canonical checksum | US-04.2, INV-08/09 | PROPOSED |
| T07-13 | tenant/ACL/masking cache isolation | US-05.3, INV-06 | PROPOSED |
| T07-14 | missing profile fails; `TEST_FAKE` cannot pass real gate | US-04.3 | PROPOSED |
| T07-15 | indivisible oversize not truncated; metric/skip reason correct | US-01.3/06.2 | PROPOSED |

Coverage: **15/15 T07** specified, **0 executed** in SPECIFY.

## D1 NFR classification

| NFR | Classification | M07 interpretation | Owner / gate |
| --- | --- | --- | --- |
| L2-NFR-01 Correctness | APPLICABLE | Blocking citation/vector/profile rules; M08 final gate separate | M07/M08 |
| L2-NFR-02 Idempotency | APPLICABLE | Duplicate chunk/vector logical effects = 0 | M07 recovery |
| L2-NFR-03 Recovery | APPLICABLE | Resume ≤5 min, committed RPO=0 | M07/M01 |
| L2-NFR-04 Structured throughput | PARTIAL_SCOPE | Report record chunk/embed throughput; 10k ingestion target belongs M02 | M07 report/M02 |
| L2-NFR-05 Document throughput | PARTIAL_SCOPE | Report chunk/embed rates; parsing/OCR rate belongs M03 and OCR deferred | M07/M03 |
| L2-NFR-06 Status API latency | PARTIAL_SCOPE | M07 emits refs/state; status P95/P99 belongs M01/L5 | M01/L5 |
| L2-NFR-07 Scalability | PARTIAL_SCOPE | Measure 1→4 workers only on independent non-provider-bound workload | M07/M01 |
| L2-NFR-08 Bounded memory | APPLICABLE | ≤2 reader pages + 1 embedding batch/work unit; bounded payload | M07 resource gate |
| L2-NFR-09 Availability boundary | PARTIAL_SCOPE | Durable state survives worker outage; API availability external | M07/L5 |
| L2-NFR-10 Security | APPLICABLE | Zero secret/body/unmasked restricted PII/vector in messages/log/errors | M07 security |
| L2-NFR-11 Least privilege | APPLICABLE | Separate reader/provider/writer identities; negative auth 100% | M07/infra |
| L2-NFR-12 Evidence coverage | APPLICABLE | Published chunks source-derived spans resolve; orphan=0 | M07/M08 |
| L2-NFR-13 Lineage coverage | APPLICABLE | 100% source/run/checkpoint/policy/profile lineage | M07/M08 |
| L2-NFR-14 Reproducibility | APPLICABLE | Chunk/hash 100%; real-model variance has provenance/tolerance | M07 |
| L2-NFR-15 Contract compatibility | APPLICABLE | Strict versions, breaking major, predecessor fixtures pass | Contract owners |
| L2-NFR-16 Observability | APPLICABLE | Correlation/usage/error codes; bounded non-sensitive labels | M07 |
| L2-NFR-17 Auditability | APPLICABLE | Retry/replay/rework/cancel/cache quarantine/provider dispatch audited | M07/M01/M08 |
| L2-NFR-18 Maintainability | APPLICABLE | Domain/application free of provider/ORM/private imports | Architecture CI |
| L2-NFR-19 Testability | APPLICABLE | Port fakes/contracts; BR/AC/NFR/test orphan=0 | CI |
| L2-NFR-20 Privacy minimization | APPLICABLE | Minimum masked external text; current revocation rechecked | M07 security |
| L2-NFR-21 Cost control | APPLICABLE | Item/token/byte/quota budgets; usage/cache reporting | M07/provider |
| L2-NFR-22 Data integrity | APPLICABLE | Payload/row/shard SHA-256 mismatch quarantines, no network retry | Integrity gate |
| L2-NFR-23 Error accessibility | APPLICABLE | Stable code/retryable/incident/field details, no message parsing | M07/L5 |
| L2-NFR-24 Retention/cleanup | PARTIAL_SCOPE | M07 declares pins/reachability; shared/M08 cleanup preserves history | M07/M08/publication |

NFR coverage: **24/24 classified** — 18 APPLICABLE, 6 PARTIAL_SCOPE, 0 silently omitted.

## Source-section coverage

| Source anchor | Covered decisions |
| --- | --- |
| D1 M07 BR01..13 / AC01..10 | Domain requirements, US-01..06, checkpoints |
| D1 section 18.3/18.5/18.8 | MVP sources, M07 responsibility, CP-L2-04 boundary |
| D2 sections 1–3 | immutable refs, evidence/access, idempotency, owner deltas |
| D2 section 5.1–5.7 | all input/chunk/identity/embed/vector/metric semantics |
| D2 section 6 | M08 review/final authority and rework dependencies |
| D2 API section | refs-only read/status surfaces; vector/content access via authorized port |
| D2 8.1/8.3/8.5 | versioned fixtures, T07 mapping, recovery/contract/NFR gates |
| D2 sections 10–11 | package/increment/DoD and handoff ownership |

## Summary

- BR: **13/13 mapped**.
- AC: **10/10 mapped**.
- T07: **15/15 mapped**, locally executed through the exact tests below.
- NFR: **24/24 classified**.
- Local implementation coverage is complete; real-model, live provider, M08 final and production
  Layer 3 evidence remain future gates.

## PLAN verification map

| Gate | Planned location | Requirements / scenarios | Evidence state |
| --- | --- | --- | --- |
| Public contracts | `tests/layer2/contract/chunking_embedding/` | BR01/04/08/09/12, strict V1 + owner bridges | NOT_IMPLEMENTED |
| Deterministic domain | `tests/layer2/unit/chunking_embedding/` | T07-01..04, T07-09..11, T07-15 | NOT_IMPLEMENTED |
| Embedding/cache/vector | unit + integration M07 suites | T07-06..08, T07-12..14 | NOT_IMPLEMENTED |
| Security/isolation | `tests/layer2/security/chunking_embedding/` | T07-05/11/13, BR06/07 | NOT_IMPLEMENTED |
| Persistence/recovery | `tests/layer2/integration/chunking_embedding/` | idempotency, fence, RPO=0, resume≤5m | NOT_IMPLEMENTED |
| Migration | integration migration tests | fresh/current upgrade after `l2m06_0001` | NOT_IMPLEMENTED |
| Resource/performance | `tests/layer2/performance/chunking_embedding/` | bounded pages/batch/RSS, report metrics | NOT_IMPLEMENTED |
| Retrieval-preparation journey | `test_cp_l2_04_retrieval_preparation.py` | M04→M07, optional M06→M07, M07→M08/artifact | NOT_IMPLEMENTED |
| Real model | integration marker `real_embedding_smoke` | pinned profile/dimension/checksum/provenance | BLOCKED_CONFIGURATION |
| Checkpoint evidence | `integration/layer2/evidence/l2-m07-*.md` | exact commit/environment/roots/commands/results | ABSENT |

Concrete design is in [plan.md](plan.md), [data-model.md](data-model.md), [contracts/](contracts/)
and [quickstart.md](quickstart.md).

## Implementation verification map — 2026-11-06

| Requirement set | Exact implementation symbols | Exact tests | Local result |
| --- | --- | --- | --- |
| BR01–BR05 / AC01–04 | `ChunkPolicy`, `pack_units`, `split_text`, `select_overlap_suffix`, `Chunk`, `affected_partitions` | dependency packing, deterministic chunking, incremental, table and token-budget tests | PASS |
| BR06–BR07 / AC05 | `authorize_current`, `authorize_outbound`, `PolicySecurityAdapter`, `scoped_cache_key` | provider-dispatch, organization-isolation and payload-safety tests | PASS |
| BR08–BR09 / AC06–08 | `EmbeddingProfile`, `reconcile_response`, `canonicalize_vector`, `InMemoryEmbeddingCache`, `ProfileRegistry` | response-integrity, cache, partial-batch, vector and profile-gate tests | PASS fake/local; real smoke BLOCKED_CONFIG |
| BR10–BR11 / AC09 | `is_low_value`, `AtomicUnit`, `mandatory_dependency_ids`, `validate_citation_segments` | low-value, table and oversize/metrics tests | PASS |
| BR12–BR13 / AC03/10 | `ChunkSet`, `Checkpoint`, `read_lineage`, `ChunkMetrics`, `serialize_vector_shard` | recovery, lineage, bounded-work and retrieval-preparation tests | PASS local/intermediate |
| T07-01..04 | packing, canonical identity, incremental and table dependency symbols above | T104–T107 exact files | PASS |
| T07-05..08 | authorization, response-integrity, cache and partial-retry symbols above | T114–T117 exact files | PASS |
| T07-09..15 | low-value, lineage, Unicode citation, token budget, vector, isolation, profile and oversize symbols above | T108–T112 and T118–T120 exact files | PASS local; real gate blocked |
| NFR01–03/08/10–23 | state machines, exact contracts, bounded batches/shards, CAS/fence, safe serializer/audit and architecture boundaries | contract/unit/security/integration/performance/architecture suites | PASS for local scope |
| NFR04–07/09/24 | provider-scale throughput, service availability and shared retention cleanup | operator/live environment | PARTIAL / NOT PROMOTED |

Evidence: `integration/layer2/evidence/l2-m07-chunking-embedding-2026-11-06.md`.

## P5 real-embedding delta — 2026-11-08

| Gate | Implementation/test | Result |
| --- | --- | --- |
| Immutable model/tokenizer/runtime/profile bindings | `M07RuntimeProfile`, `load_m07_runtime_profile` | PASS_LOCAL_VALIDATION |
| Real provider adapter | `HttpModelGateway` with pinned tokenizer and embedding operations | IMPLEMENTED / NOT_CONFIGURED |
| Real smoke semantics | inference, exact dimension, finite/non-zero/L2 FLOAT32_LE checksum and SQL descriptor restart readback | IMPLEMENTED / SKIPPED_CONFIGURATION |
| Configured real inference | `test_real_embedding_smoke.py` | BLOCKED_CONFIGURATION — profile absent |
| Drive M01→M07→M08 journey | P5 runbook | BLOCKED_INPUT_AND_INFRASTRUCTURE |

The existing TEST_FAKE path remains fixture-only and is not used as evidence for these gates.
