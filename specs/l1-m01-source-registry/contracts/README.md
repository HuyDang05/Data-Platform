# L1-M01 Reviewed Implementation Contracts

Wave S2 approved these version `1.0` shapes for implementation on 2026-10-11. They are an
implementation baseline for CP00/CP01, not a claim that a runtime has been deployed or published.

| File | Candidate owner | Consumers | Purpose |
| --- | --- | --- | --- |
| `openapi-management-v1.yaml` | L1-M01 by operation | L5 | Management commands/queries |
| `source-registration-v1.schema.json` | L1-M01 | M02, M03, L5 | L1-C01 identity/lifecycle projection |
| `source-config-version-v1.schema.json` | L1-M01 | M02, M03 | L1-C02 immutable typed config |
| `source-lifecycle-event-v1.schema.json` | L1-M01 | M03/audit consumers | Mutation fact envelope |
| `revoke-read-reference-intent-v1.schema.json` | L1-M01 | M03 | Idempotent revoke request |
| `revoke-read-reference-outcome-v1.schema.json` | M03 (proposed) | L1-M01/L5 projection | Correlated accepted/final outcome; consumed stub |
| `problem-details-v1.schema.json` | Layer 1 API owner TBD | L5/API clients | L1-C09 safe error candidate |

## Wave S2 decisions

1. M03 owns Connector Read Reference lifecycle, M02 owns reader capability, and M01 requests
   revocation only through its durable intent contract.
2. L1-C01/L1-C02/L1-C09 are registered for M01 implementation; publish facts remain M03-owned.
3. Contracts use strict version `1.0`; Disable returns `202/PENDING`; ingress maps authenticated
   tenant/actor/roles to organization/principal/roles; M01 owns its append-only audit ledger.
4. Schema/example and consumer-fixture verification remains required CP00 evidence.

