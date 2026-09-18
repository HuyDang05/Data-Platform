# F003 OpenAPI Gold Fixtures

This directory defines the synthetic Customer 360/Returns API used to validate F003 REST
metadata discovery. It contains no business records, real endpoint, credential or secret.

## Planned Fixture Family

```text
openapi/
├── README.md
├── source-registration.json
├── gold-v1.json
├── v1/             # baseline OpenAPI 3.1.1 root document (T027)
├── v2/             # schema/security/removal drift (T062)
├── external/       # approved referenced schemas (T027)
└── variants/       # invalid/blocked/circular/identity cases (T027)
```

Phase 1 intentionally creates the manifest and registration input only. T027/T062 add the
actual OpenAPI documents and expected transition material.

## Baseline Contract

In-scope operations:

- `GET /customers/{id}`
- `GET /orders/{id}`
- `GET /returns/{id}`
- `POST /returns`
- `PATCH /returns/{id}`

Excluded operation:

- `POST /admin/reindex`

The documents must exercise path/query/header parameters, request body, multiple response
statuses, JSON schemas, non-secret security declarations, a deprecated operation, local and
approved external references, and missing/duplicate `operationId` variants.

## Counter Boundary

The future HTTP fixture keeps separate counters for:

- root specification requests;
- external-reference requests;
- requests to every described business path.

Every source test and discovery acceptance run requires business-path requests to remain zero.
Specification/reference requests are metadata access and are reported separately.

## Safety and Reproducibility

- All names and schemas are synthetic.
- Examples must not contain credential, token or realistic PII.
- Expected metadata is maintained independently in `gold-v1.json`.
- Fixture content checksums are added with the actual documents, not invented in advance.
- No fixture script may call a described operation to infer metadata.
