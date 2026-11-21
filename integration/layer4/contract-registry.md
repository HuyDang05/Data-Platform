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

## L4-M03 DRAFT additions

| Contract | Producer | Consumers | Maturity | Compatibility evidence |
| --- | --- | --- | --- | --- |
| `data-platform.l4.m03.structured-execution.v1` | L4-M02/M08 composition | L4-M03 | DRAFT | `tests/layer4/contract/structured_retriever/test_v1_schema_parity.py` and producer compatibility tests |
| `data-platform.l4.m03.structured-result.v1` | L4-M03 | L4-M01/M06/M07 | DRAFT | strict result examples and status/integrity tests |

M03 runtime availability is disabled. Registration records implemented schemas only; it does not
mean that M02, M08, or L3-M01 accepted the dependency decision.
