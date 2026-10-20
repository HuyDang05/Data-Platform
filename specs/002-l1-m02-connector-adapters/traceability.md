# Traceability — L1-M02 Business Logic

**Status**: Implemented and verified as `BUSINESS_LOGIC_ONLY`; L1-CP02 remains DRAFT.  
**Evidence label for this phase**: `BUSINESS_LOGIC_ONLY`.

| Requirement | Design element | Test/evidence | Phase status |
| --- | --- | --- | --- |
| BR01, BR03 / AC01–02 | AdapterCatalog, selection, exact resolver, C03, compatibility report | registry/application/M01 tests | Verified business logic |
| BR02 / AC12 | strict module contracts; discovery/reader type separation | schema and architecture tests | Verified business logic |
| BR04 / AC11 | public contracts contain no secret field | schema-field review only | Contract invariant now; runtime security deferred |
| BR05 / AC04–09 | cursor/page model and deterministic continuation rules | cursor binding/corruption and page-order unit tests | Business semantics now; resource/timing evidence deferred |
| BR06 / AC09–10 | normalized category/retryability only | classification table unit tests | Classification now; retry execution/timing deferred |
| BR07 / AC03 | PostgreSQL permitted-operation policy and canonical metadata | pure policy/normalizer tests | Verified policy; statement audit deferred |
| BR08 / AC04 | MongoDB permitted-operation policy and UNAVAILABLE semantics | pure policy/normalizer tests | Verified policy; command audit deferred |
| BR09 / AC05 | S3-compatible permitted-operation policy and object metadata | pure policy/normalizer tests | Verified policy; MinIO audit deferred |
| BR10 / AC06 | Drive permitted-operation policy and file metadata | pure policy/normalizer tests | Verified policy; Drive parity/audit deferred |
| BR11 / AC07 | OpenAPI permitted-operation policy and descriptor model | pure policy/parser-fact tests | Verified policy; network/access audit deferred |
| BR12 / AC08 | MCP permitted-operation policy and descriptor model | pure policy/normalizer tests | Verified policy; protocol server audit deferred |
| BR13 / AC09–11 | NormalizedAdapterErrorV1 | mapper/category/contract tests | Business mapping now; sink scans deferred |
| BR14 / AC12 | version/compatibility rules and strict schemas | compatibility and historical null-pin tests | Verified business logic |
| M02-CL-01 | M01-owned select/exact descriptor reader port | M01 consumer + M02 provider fixture | Resolved A |
| M02-CL-02 | pre-DRAFT selection and atomic pin persistence | M01 register/create/rollback/idempotency tests | Resolved A |
| M02-CL-03 | explicit C03/C04/C05/C10 ownership | contract registry review and architecture test | Resolved in plan |
| M02-CL-04 | production composition approval/evidence | future activation gate | Deferred |

## NFR disposition

| NFR group | Disposition in this phase |
| --- | --- |
| NFR18 dependency direction, NFR20 compatibility, applicable contract portion of NFR21 | Verified by architecture, contract, lint, and type gates. |
| NFR05 prohibited business operations | Pure policy assertions now; real-provider audit later. |
| NFR02/03/16 and remaining security hardening | Deferred by user scope; no completion claim. |
| NFR07/08/09/15 performance/resource/observability | Deferred by user scope; pagination semantics only are modeled now. |
| NFR01 TLS, NFR14 runtime correlation | Deferred with provider/runtime infrastructure. |
| NFR19 coverage | Repository suite 217 PASS; 86.09% coverage. Provider integration remains deferred. |

## Evidence

- `integration/layer1/evidence/l1-m02-business-logic-gates.md`
- contract verification output for all L1-M02 candidate schemas/examples;
- descriptor/selection/exact-resolution matrix;
- six-source pure policy matrix;
- M01 pinning compatibility report;
- architecture dependency report;
- deterministic CP02 business-journey report labeled non-checkpoint evidence.

Verified results are recorded in `integration/layer1/evidence/l1-m02-business-logic-gates.md`.
Operational AC03–AC11 and L1-NFR-01/02/03/05(runtime)/07/08/09/14/15/16 remain deferred.
L1-CP02 remains DRAFT; deterministic fakes are not operational evidence.

## 2026-10-16 Wave B convergence

H01/H02 now map to `wave-b-config-v1.schema.json`, `infrastructure/wave_b.py`, the Wave B adapter
tests and the shared six-core conformance test. DynamoDB/Cassandra/SharePoint are `BETA`, not
`AVAILABLE`; live credential/provider/rate-limit/deadline/cancellation proof remains T096/T098.
The authoritative support/evidence matrix is
`integration/layer1/evidence/l1-m02-six-connector-conformance.md`.
