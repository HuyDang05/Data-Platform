# Layer 4 contract registry

Status recorded 2026-11-21 at baseline `d6b22672ce6507909dcd849433b5f59c9a441020`.
Every L4-M02 entry is **DRAFT**; registration is not runtime publication or checkpoint PASS.

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m02.planning-request.v1` | L4-M01/M08 orchestration | L4-M02 | DRAFT | `tests/layer4/contract/retrieval_planner/test_v1_schema_parity.py` |
| `data-platform.l4.m02.planning-decision.v1` | L4-M02 | L4-M01 | DRAFT | schema/examples and M01-shape fixture |
| `data-platform.l4.m02.retrieval-plan.v1` | L4-M02 | L4-M03-M07 | DRAFT | public-surface and consumer compatibility fixtures |

V1 rejects unknown fields and major versions. Changes to mode, reason, step, necessity, binding,
filter, budget or dependency semantics require V2 and a migration/consumer decision. Additive optional
diagnostics require producer/consumer tests.

Blocked producer dependencies: accepted L4-M08 policy context, L3-M02 query-profile source,
L3-M03/M04 CURRENT token mapping, heterogeneous filter pushdown and the absent
`DocumentMention -> Order` relation. No private import or synthesized compatibility is permitted.

## L4-M03 DRAFT additions

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m03.structured-execution.v1` | L4-M02/M08 composition | L4-M03 | DRAFT | `tests/layer4/contract/structured_retriever/test_v1_schema_parity.py` and producer compatibility tests |
| `data-platform.l4.m03.structured-result.v1` | L4-M03 | L4-M01/M06/M07 | DRAFT | strict result examples and status/integrity tests |

M03 runtime availability is disabled. Registration records implemented schemas only; it does not
mean that M02, M08, or L3-M01 accepted the dependency decision.

## L4-M08 DRAFT additions

Recorded 2026-11-22 against source baseline `3604c9ce2c06f9080cc151a811e6aa103a2dd54e`
with the M08 implementation candidate in a dirty worktree.

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m08.policy-decision.v1` | L5 policy authority or governed PoC/M08 | M01/M08 | DRAFT | `d2155153336fdabd8309e2af80872e21a38867e184112374095a0cd38cd58f7b`; `tests/layer4/contract/access_policy/` |
| `data-platform.l4.m08.authorized-query-context.v1` | M08 | M01-M07 | DRAFT | `18cdd58d008d881d391d0e8c58095cfd37e3cf3b27dc4be94cee754c83d84b1d`; lossless/fail-closed adapter tests |
| `data-platform.l4.m08.enforcement.v1` | producer adapters/M08 | M01/M07/M08 | DRAFT | `c06b2ba2c56907b2a587c6bfe4d1796486080a8309251954c5e0666391b3136d`; capability, hit and POST tests |
| `data-platform.l4.m08.revalidation-audit.v1` | policy/snapshot authorities/M08 | M01/audit owner | DRAFT | `394e5b083d1c1eff6274616837924f89889798e5e658c818e8a2f6c16f429b32`; race, safe-audit and release-gate tests |

V1 normalizes owner checksum spellings only at adapters and rejects unknown fields/states. Changes
to decision, filter, action, status or retry semantics require V2. The PoC catalog and local tests
are `LOCAL_CANDIDATE`; registration does not publish the contracts, accept producer capabilities,
provide Layer 5 policy authority, or promote CP02-CP06. M08 stays disabled by default.

## L4-M07 DRAFT additions

Recorded 2026-11-22 against implementation baseline `7f9385f698d9cd7f9002d3ef952c309006b8fe61`
with a dirty worktree containing the M07 candidate.

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m07.compose-request.v1` | L4-M01 orchestration from M02/M08/M03-M06 | L4-M07 | DRAFT | `f9220fde5615256a62e950d0e7c41d4447666f72c68856d52260d0a30b21422e`; `tests/layer4/contract/context_evidence_composer/` |
| `data-platform.l4.m07.composed-context.v1` | L4-M07 | L4-M08 POST and L4-M01 | DRAFT | `009b95ff1a024359da23a73c9c6041aa28fe2961f1002d3418e4b3c7ef8aa2c9`; schema parity, POST-address, and handoff candidate tests |

M07 is disabled by default. Registration records strict schemas and local compatibility evidence;
it does not publish a client response, accept the missing M08 context/POST contract, close D-02
through D-08, or promote CP00/CP02-CP06. Changes to identity, support/citation, score, status,
disposition, redaction-address, or locator semantics require V2.

## L4-M05 DRAFT additions

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m05.graph-execution.v1` | L4-M01/M02/M08 composition | L4-M05 | DRAFT | `47be44c7d9218c5af6c9547dd3d527df2cf05586c4cc3b47cf34e7b63323080e`; `tests/layer4/contract/graph_retriever/` |
| `data-platform.l4.m05.graph-result.v1` | L4-M05 | L4-M01/M06/M07/M08 | DRAFT | `11a8a6a305426e4facc6acfd4e05ecc3910ef839e184cbef135909be46c0a4c7`; topology/evidence/handoff fixtures |

M05 capability is disabled by default. Registration records implemented strict schemas and local
compatibility evidence only. It does not mean M02/M08/L3-M03/L3-M04 contracts or real Neo4j serving
are accepted or available.

## L4-M05 DRAFT additions

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m05.graph-execution.v1` | L4-M01/M02/M08 composition | L4-M05 | DRAFT | `47be44c7d9218c5af6c9547dd3d527df2cf05586c4cc3b47cf34e7b63323080e`; `tests/layer4/contract/graph_retriever/` |
| `data-platform.l4.m05.graph-result.v1` | L4-M05 | L4-M01/M06/M07/M08 | DRAFT | `11a8a6a305426e4facc6acfd4e05ecc3910ef839e184cbef135909be46c0a4c7`; topology/evidence/handoff fixtures |

M05 capability is disabled by default. Registration records implemented strict schemas and local
compatibility evidence only. It does not mean M02/M08/L3-M03/L3-M04 contracts or real Neo4j serving
are accepted or available.

## L4-M04 DRAFT additions

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m04.semantic-execution.v1` | L4-M02/M08 composition | L4-M04 | DRAFT | `d38d24caec2d431445f65a2e9b2a74c23aa0bd4d9a0af8287984b39a8035d30e`; `tests/layer4/contract/semantic_retriever/` |
| `data-platform.l4.m04.semantic-result.v1` | L4-M04 | L4-M01/M07 | DRAFT | `401a17f2b666a88cda1d7addfa569f8edda95e4cf18c68b55b5d8978f6ceec3f`; pointer/fusion/handoff fixtures |

M04 capability is disabled by default. Registration records strict implemented schemas and local
compatibility evidence only. It does not mean query-preparation, M08 PRE_RANK, L3 CURRENT binding,
pgvector or M07 composition capabilities are accepted or available.

## L4-M04 DRAFT additions

| Contract | Producer | Consumers | Maturity | Schema SHA-256 / compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m04.semantic-execution.v1` | L4-M02/M08 composition | L4-M04 | DRAFT | `d38d24caec2d431445f65a2e9b2a74c23aa0bd4d9a0af8287984b39a8035d30e`; `tests/layer4/contract/semantic_retriever/` |
| `data-platform.l4.m04.semantic-result.v1` | L4-M04 | L4-M01/M07 | DRAFT | `401a17f2b666a88cda1d7addfa569f8edda95e4cf18c68b55b5d8978f6ceec3f`; pointer/fusion/handoff fixtures |

M04 capability is disabled by default. Registration records strict implemented schemas and local
compatibility evidence only. It does not mean query-preparation, M08 PRE_RANK, L3 CURRENT binding,
pgvector or M07 composition capabilities are accepted or available.

## L4-M03 DRAFT additions

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m03.structured-execution.v1` | L4-M02/M08 composition | L4-M03 | DRAFT | `tests/layer4/contract/structured_retriever/test_v1_schema_parity.py` and producer compatibility tests |
| `data-platform.l4.m03.structured-result.v1` | L4-M03 | L4-M01/M06/M07 | DRAFT | strict result examples and status/integrity tests |

M03 runtime availability is disabled. Registration records implemented schemas only; it does not
mean that M02, M08, or L3-M01 accepted the dependency decision.

## L4-M01 ACCEPTED_LOCAL additions

Recorded 2026-11-23 after Huy approved OQ-01 through OQ-05. This is local contract
acceptance only; real producer/consumer CP02 and measured CP06 remain BLOCKED.

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m01.knowledge-query.v1` | L4-M01 | M01 application | ACCEPTED_LOCAL | CP00 schema/runtime/example/OpenAPI parity |
| `data-platform.l4.m01.governed-knowledge-response.v1` | L4-M01 | applications and agents | ACCEPTED_LOCAL | CP00 referential and negative contract tests |
| `data-platform.l4.m01.safe-error.v1` | L4-M01/shared | enabled REST consumers | ACCEPTED_LOCAL | shared `ErrorEnvelope`, concealment and REST mapping tests |
| `data-platform.l4.m01.audit-metadata.v1` | L4-M01 | audit sink | ACCEPTED_LOCAL | allowlist/redaction tests; real acknowledgement target BLOCKED |
| `data-platform.l4.m01.capability-snapshot.v1` | L4-M01 | operators and clients | ACCEPTED_LOCAL | fail-closed CP01 projection; real dependency readiness BLOCKED |

Evidence: `integration/layer4/evidence/CP00/README.md` and
`integration/layer4/evidence/CP01/README.md`. Code presence never promotes an upstream
DRAFT/BLOCKED dependency or publishes an unavailable capability.
