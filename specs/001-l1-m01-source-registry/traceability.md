# Plan Traceability — L1-M01

**Status**: Business implementation verified; PostgreSQL environment proof remains pending.

| Requirement | Design surface | Planned verification | Evidence target |
| --- | --- | --- | --- |
| BR01/AC01 | LogicalSource, register UoW, OpenAPI POST /sources | unit + API integration | `EV-L1-M01-REGISTER` |
| BR02 | source type-kind value mapping | parameterized unit/contract | `EV-L1-M01-CLASSIFY` |
| BR03–04/AC02 | six endpoint/scope unions and schema | contract + parameterized validation | `EV-L1-M01-CONFIG-SCHEMA` |
| BR05/AC07 | credential metadata port/snapshot | fake-port unit + integration matrix | `EV-L1-M01-CREDENTIAL` |
| BR06/AC11 | AuthorizationContext, owner port, denial audit | role/org security tests | `EV-L1-M01-AUTHZ` |
| BR07/AC05 | immutable config table/state machine | domain + DB integration | `EV-L1-M01-VERSIONING` |
| BR08 | static validation pipeline | contract/domain property-style matrix | `EV-L1-M01-STATIC-VALIDATION` |
| BR09/AC08 | publish facts/descriptor ports and locked publish UoW | fake-gate matrix + concurrency | `EV-L1-M01-PUBLISH` |
| BR09/AC09 | DISABLED + audit/outbox/receipt, revoke schemas | fault integration + CP01 | `EV-L1-CP01-REVOKE` |
| BR09/AC10 | archive confirmation digest/terminal lifecycle | lifecycle + token replay tests | `EV-L1-M01-ARCHIVE` |
| BR10 | projections, health read model, stable cursor | query integration | `EV-L1-M01-QUERY` |
| BR11/AC04 | command receipts/canonical hash | retry/crash/idempotency matrix | `EV-L1-M01-IDEMPOTENCY` |
| BR11/AC06 | strong ETag/row version | competing-client integration | `EV-L1-M01-ETAG` |
| BR12/AC12 | M01 audit/outbox and sanitization | transaction fault + secret scan | `EV-L1-M01-AUDIT-REDACTION` |
| Contracts | OpenAPI + six JSON schemas | CP00 producer/consumer validation | `EV-L1-CP00-CONTRACTS` |
| Constitution | module package/import/migration ownership | architecture + fresh migration | `EV-L1-M01-ARCH-MIGRATION` |

## Verification closure

- BR01–BR12 and AC01–AC12 have concrete implementation in
  `src/data_platform/layer1/source_registry/` and executable contract/unit/API/CP01 tests under
  `tests/layer1/`.
- CP00 evidence: `integration/layer1/evidence/l1-cp00-source-registry.md`.
- CP01 evidence: `integration/layer1/evidence/l1-cp01-source-registry.md`.
- Quality evidence: `integration/layer1/evidence/l1-m01-quality-gates.md`.
- Real PostgreSQL empty-database migration, downgrade and concurrent transaction proof is still
  open; adapter-level DDL/mapping/UoW/locking tests must not be represented as that proof.
- Deferred NFR IDs remain outside completion claims until their dedicated clarification adds
  measurable verification.

## 2026-10-22 multi-connector configuration delta

| Requirement | Contract / implementation | Verification | Status |
| --- | --- | --- | --- |
| Drive source configuration | `source-config-version-v1.schema.json`; Drive endpoint/scope runtime values | configuration schema/domain tests | PASS |
| Service-account isolation | encrypted credential vault; opaque M01 credential reference | vault restart/invalid-input and registration secret-canary tests | PASS |
| Persistence compatibility | existing versioned JSON endpoint/scope and adapter snapshot columns | migration check; no relational migration required | PASS |
| Drive execution | M02 runtime registry/composition | production default | `UNAVAILABLE` / not promoted |

## 2026-10-23 Service Account hardening

The typed Service Account vault now enforces the reviewed required fields, whitelist and 64 KiB
limit, encrypts once, resolves/revokes by organization, records actor context, and returns only a
safe receipt. Unit and gateway tests cover restart, isolation, unknown fields, redaction and failed
registration rollback. See `integration/layer1/evidence/l1-google-drive-onboarding-2026-10-23.md`.

## 2026-10-24 closure status

The canonical management composition now uses durable source/config rows, an encrypted
organization-scoped credential-reference vault and sanitized source/detail projections. The full
461-test gate and security marker pass. Atlas create/discover persistence after API/worker restart,
real database reconnect/concurrency and cutover evidence remain `PENDING_EXTERNAL`; M01 does not
independently promote CP03-v2.
