# Layer 4 checkpoints

Status recorded 2026-11-21. Local evidence never promotes a real integration checkpoint.

## L4-M08 access policy enforcement candidate (2026-11-22)

| Checkpoint | Owners | Current status | Blocking exit | Next evidence |
| --- | --- | --- | --- | --- |
| L4-CP00 | M08 + policy/M01-M07 owners | BLOCKED (DRAFT schemas verified; local tests PASS) | Owners accept policy, context, capability, M07 POST and revalidation contracts | Contract owner review |
| L4-CP01 | M08 + M01/M07 | LOCAL CANDIDATE PASS | Replace PoC authority and accept public release handoff | Accepted policy/M01/M07 lane |
| L4-CP02 | M08 + M03/M06/L3-M01/M04 | BLOCKED | Accepted pre-limit filters and real structured/lineage authority | Real target publication |
| L4-CP03 | M08 + M04/L3-M02 | BLOCKED (unsupported fails closed locally) | Accepted source/field/row pre-top-k capability | Real target publication |
| L4-CP04 | M08 + M05/L3-M03/M04 | BLOCKED (unsupported fails closed locally) | Accepted asset/source/classification/field/row pre-path capability | Real target publication |
| L4-CP05 | M08 + M07/M01 | BLOCKED | Accepted complete address graph, support repair and release handoff | Owner acceptance and real composition lane |
| L4-CP06 | Platform + M08 | BLOCKED | Real Layer 5 policy authority, four stores, races, transport parity and same-SHA performance | Clean immutable candidate |

| Checkpoint | Owner | L4-M02 status | Blocker / corrective task | Retest |
| --- | --- | --- | --- | --- |
| L4-CP00 | L4-M02 + contract producers | BLOCKED | M08/L3 owners must accept DRAFT mappings | After producer acceptance |
| L4-CP02 | L4-M02, M08, L3-M01/M04 | BLOCKED (local PASS) | Run real policy/curated/head/receipt/lineage targets | On target publication |
| L4-CP03 | L4-M02, L3-M02 | BLOCKED (local PASS) | Publish exact text profile/filter metadata and real target | On target publication |
| L4-CP04 | L4-M02, L3-M03/M04 | BLOCKED (local PASS) | Publish token mapping and typed path target; relation gap remains | On target publication |
| L4-CP05 | L4-M01/M03-M07 | BLOCKED | Orchestrator/retriever must consume required/optional semantics | After consumer wiring |
| L4-CP06 | Platform + L4-M02 | BLOCKED | Commit one SHA, unlock `.tmp/pytest`, rerun full and real lanes | Next candidate |

## L4-M03 status

| Checkpoint | Owner | L4-M03 status | Blocker / corrective task | Retest |
| --- | --- | --- | --- | --- |
| L4-CP00 | M03 + M02/M08/L3-M01 | BLOCKED (DRAFT schemas verified) | Producer owners accept tagged directive, full binding, obligations and PRE_LIMIT_PAGE proof | After producer acceptance |
| L4-CP02 | M03 + L3-M01/M04 | BLOCKED (partial local PASS: 80 tests) | Finish AC01-AC18 local matrix, then run >501/denied-first PostgreSQL and receipt/projection fixtures | After local completion and target publication |
| L4-CP05 | M03 + M01/M06/M07/M08 | BLOCKED | Run real required/optional and citation handoff slice | After CP02 real lane |
| L4-CP06 | Platform + M03 | BLOCKED | Clear ruff/write issue, run full coverage and real race/performance lanes on one immutable SHA | Next candidate |

## L4-M07 status

Status recorded 2026-11-22 against dirty candidate baseline
`7f9385f698d9cd7f9002d3ef952c309006b8fe61`.

| Checkpoint | Owner | L4-M07 status | Blocker / corrective task | Retest |
| --- | --- | --- | --- | --- |
| L4-CP00 | M07 + M01/M08/M03-M06 | BLOCKED (DRAFT schemas verified; local tests PASS) | Owners accept exact authority, producer envelope, support/status, and POST handoff V1 contracts | After D-02–D-07 owner acceptance |
| L4-CP02 | M07 + M03/M06/real stores | BLOCKED (local candidate PASS) | Run accepted structured+lineage CURRENT/PINNED/PARTIAL/revoke lane on real targets | After D-04/D-07/D-08 close |
| L4-CP03 | M07 + M04 | BLOCKED (local no-refusion PASS) | Run accepted pointer-only M04 handoff on locked real corpus/profile | After D-02/D-08 close |
| L4-CP04 | M07 + M05/M06/L3 graph | BLOCKED (local missing-edge PASS) | Publish edge evidence and run real directed Neo4j evidence lane | After D-03/D-04/D-08 close |
| L4-CP05 | M07 + M01/M03-M08 | BLOCKED (local compound PASS) | Accept M08 authority/POST and run mask/drop, failure, conflict, and revalidation races | After D-05–D-08 close |
| L4-CP06 | Platform + M07 | BLOCKED (33 focused and 377 Layer 4 tests PASS) | Raise repository coverage 80.19%→85%, clear 9 non-M07 mypy errors, then run real four-modality one-SHA lane | Clean immutable candidate |

## L4-M05 status

| Checkpoint | Owner | L4-M05 status | Blocker / corrective task | Retest |
| --- | --- | --- | --- | --- |
| L4-CP00 | M05 + M02/M08/L3-M03/M04 | BLOCKED (DRAFT schemas verified) | Producers accept tagged directive, exact binding/response proof, total PRE_TRAVERSAL mapping, PINNED audit, evidence and denial rules | After producer acceptance |
| L4-CP04 | M05 + L3-M03/M04/Neo4j | BLOCKED (local PASS: 50 tests, 86.05% M05 coverage) | Run T045-T048 real producer, Neo4j isolation/recovery/race and locked latency lanes on one immutable SHA | On L3-CP05 and producer publication |
| L4-CP05 | M05 + M01/M02/M06/M07/M08 | BLOCKED | Run T049 real required/optional, evidence-gap/full-lineage, revoke and bounded-latency composition slice | After real CP04 |
| L4-CP06 | Platform + M05 | BLOCKED | Run repository-wide quality/coverage and all real lanes from a clean immutable SHA | Next clean candidate |

## L4-M05 status

| Checkpoint | Owner | L4-M05 status | Blocker / corrective task | Retest |
| --- | --- | --- | --- | --- |
| L4-CP00 | M05 + M02/M08/L3-M03/M04 | BLOCKED (DRAFT schemas verified) | Producers accept tagged directive, exact binding/response proof, total PRE_TRAVERSAL mapping, PINNED audit, evidence and denial rules | After producer acceptance |
| L4-CP04 | M05 + L3-M03/M04/Neo4j | BLOCKED (local PASS: 50 tests, 86.05% M05 coverage) | Run T045-T048 real producer, Neo4j isolation/recovery/race and locked latency lanes on one immutable SHA | On L3-CP05 and producer publication |
| L4-CP05 | M05 + M01/M02/M06/M07/M08 | BLOCKED | Run T049 real required/optional, evidence-gap/full-lineage, revoke and bounded-latency composition slice | After real CP04 |
| L4-CP06 | Platform + M05 | BLOCKED | Run repository-wide quality/coverage and all real lanes from a clean immutable SHA | Next clean candidate |

## L4-M04 status

| Checkpoint | Owner | L4-M04 status | Blocker / corrective task | Retest |
| --- | --- | --- | --- | --- |
| L4-CP00 | M04 + M02/M08/L3 producers | BLOCKED (DRAFT schemas verified) | Owners accept preparation, PRE_RANK and CURRENT projection contracts | After producer acceptance |
| L4-CP03 | M04 + preparation/L3 owners | BLOCKED (local PASS: 79 tests) | Run real preparation, pgvector, locked 391/26 corpus, HNSW and race lanes (T045-T048) | On target publication |
| L4-CP05 | M04 + M01/M02/M07/M08 | BLOCKED | Run the real no-refusion pointer-preserving composition slice (T049/T052) | After real CP03 |
| L4-CP06 | Platform + M04 | BLOCKED | Raise repository coverage from 79.91% to 85%, clear out-of-scope full Ruff/mypy failures, then run real lanes on one immutable SHA | Next candidate |

## L4-M04 status

| Checkpoint | Owner | L4-M04 status | Blocker / corrective task | Retest |
| --- | --- | --- | --- | --- |
| L4-CP00 | M04 + M02/M08/L3 producers | BLOCKED (DRAFT schemas verified) | Owners accept preparation, PRE_RANK and CURRENT projection contracts | After producer acceptance |
| L4-CP03 | M04 + preparation/L3 owners | BLOCKED (local PASS: 79 tests) | Run real preparation, pgvector, locked 391/26 corpus, HNSW and race lanes (T045-T048) | On target publication |
| L4-CP05 | M04 + M01/M02/M07/M08 | BLOCKED | Run the real no-refusion pointer-preserving composition slice (T049/T052) | After real CP03 |
| L4-CP06 | Platform + M04 | BLOCKED | Raise repository coverage from 79.91% to 85%, clear out-of-scope full Ruff/mypy failures, then run real lanes on one immutable SHA | Next candidate |

## L4-M03 status

| Checkpoint | Owner | L4-M03 status | Blocker / corrective task | Retest |
| --- | --- | --- | --- | --- |
| L4-CP00 | M03 + M02/M08/L3-M01 | BLOCKED (DRAFT schemas verified) | Producer owners accept tagged directive, full binding, obligations and PRE_LIMIT_PAGE proof | After producer acceptance |
| L4-CP02 | M03 + L3-M01/M04 | BLOCKED (partial local PASS: 80 tests) | Finish AC01-AC18 local matrix, then run >501/denied-first PostgreSQL and receipt/projection fixtures | After local completion and target publication |
| L4-CP05 | M03 + M01/M06/M07/M08 | BLOCKED | Run real required/optional and citation handoff slice | After CP02 real lane |
| L4-CP06 | Platform + M03 | BLOCKED | Clear ruff/write issue, run full coverage and real race/performance lanes on one immutable SHA | Next candidate |
