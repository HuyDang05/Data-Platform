# L1-M02 six-connector conformance and support matrix

Date: 2026-10-16. Decision: `PARTIAL`; no connector is `AVAILABLE`.

## Catalog support matrix

| Key | Scope | Kind | Runtime | Binding | Allowed action | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| mongodb | THESIS_CORE | NOSQL | BETA | yes | VIEW | metadata adapter + local conformance; live provider/E2E pending |
| dynamodb | THESIS_CORE | NOSQL | BETA | yes | VIEW | ListTables/DescribeTable adapter + local conformance; live AWS pending |
| cassandra | THESIS_CORE | NOSQL | BETA | yes | VIEW | system-schema adapter + local conformance; live cluster pending |
| s3-compatible | THESIS_CORE | UNSTRUCTURED_FILE | BETA | yes | VIEW | metadata adapter + local conformance; live provider/E2E pending |
| google-drive | THESIS_CORE | UNSTRUCTURED_FILE | BETA | yes | VIEW | files.list adapter + local conformance; live provider pending |
| sharepoint | THESIS_CORE | UNSTRUCTURED_FILE | BETA | yes | VIEW | Graph site/drive metadata adapter + local conformance; live tenant pending |
| postgresql | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | legacy/reference only; operational store unchanged |
| mysql | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | catalog definition only |
| snowflake | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | catalog definition only |
| bigquery | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | catalog definition only |
| kafka | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | catalog definition only |
| salesforce | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | catalog definition only |
| rest-api | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | catalog definition only |
| tableau | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | catalog definition only |
| power-bi | CATALOG_ONLY | — | NOT_IMPLEMENTED | no | VIEW | catalog definition only |

## Verification

`pytest tests/layer1/unit/connector_adapters tests/layer1/contract/connector_adapters -q
--no-cov --basetemp=.pytest-tmp-core6` passed 54 tests. The shared parameterized test executes
validate/discover/cleanup and payload-exclusion assertions for all six core adapters. Wave B tests
also cover provider pagination inputs, native metadata shape and sanitized timeout/auth failures.

This evidence is local and deterministic. It is insufficient for `AVAILABLE`: opt-in credential
security, live provider conformance, rate/deadline/cancellation evidence and full E2E remain open.

## Rollback

Revert Wave B bindings to `NOT_IMPLEMENTED`, remove their adapter factories from composition, and
retain the 15 catalog definitions as VIEW-only. Do not alter source history, PostgreSQL/Supabase,
credentials or legacy regression fixtures.
