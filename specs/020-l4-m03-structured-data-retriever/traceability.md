# Traceability: L4-M03 Structured Data Retriever

| Requirements | Design | Acceptance | Planned evidence | Gate |
| --- | --- | --- | --- | --- |
| FR01, FR05 | context coherence; R-02/R-03 | AC01, AC10 | authority unit + zero-call spy | CP01 local; CP02 real |
| FR02, FR03, FR14 | tagged directive; query matrix | AC02, AC03, AC17 | six mapping contracts + architecture | CP00 BLOCKED on M02 |
| FR04 | PRE_LIMIT_PAGE proof; R-04 | AC11, AC12 | denied-first + >501 PostgreSQL | CP02 BLOCKED |
| FR06, FR07, FR12, FR15 | full binding + atomic validation | AC07-AC09 | M01/M04 contract + snapshot race | CP02 BLOCKED |
| FR08, FR09, FR24 | one-call budget; R-06 | AC01, AC03, AC15 | call spy + deadline/cancellation | local then CP02/06 |
| FR10 | pagination disabled; R-05 | AC13 | cross-context cursor security | GAP pending owner |
| FR11, FR13 | atomic envelope/artifact; R-07 | AC09, AC10, AC14 | contradiction/limit/mismatch | CP02 |
| FR16, FR17 | field/normalized values | AC05, AC06 | golden + recursive properties | CP02 local |
| FR18, FR19 | typed hits + unverified lineage | AC03, AC04, AC16 | item family + M06 contract | CP02 |
| FR20, FR21 | closed status/copied necessity | AC14 | status/necessity matrix | CP02/05 |
| FR22 | safe codes; R-12 | AC10, AC11, AC13 | canary/non-enumeration | CP01/02/06 |
| FR23 | page determinism; R-10 | AC18 | replay/permuted input | CP02 local; CP06 real |
| FR25 | strict V1/public boundary | AC01-AC18 | schema/version/architecture | CP00/06 |

## Producer blockers before executable tasks are READY

1. M02 publishes `StructuredQueryDirectiveV1` and retains `projection_version`.
2. M08 and L3-M01 accept lossless authorization/obligation mapping.
3. L3-M01 proves PRE_LIMIT_PAGE query/filter and receipt/projection semantics.
4. Cursor ownership binds policy/principal/purpose or pagination remains disabled.
5. L3-M01 clarifies GET_ENTITY include flags, relation direction and page ordering.

These blockers do not prevent contract/domain/local mapper tasks after CP00 review. They do prevent
real structured composition and any CP02 PASS claim.
