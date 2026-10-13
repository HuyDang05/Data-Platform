# Layer 1 — Integration & Connector

Status: **MODULE-LOCAL / INCOMPLETE / GLOBALLY DISABLED**.

Layer 1 contains exactly three module ownership boundaries:

1. L1-M01 — Source Registry & Connection Configuration.
2. L1-M02 — Connector & Protocol Adapters.
3. L1-M03 — Connection Validation & Source Discovery.

Allowed responsibility is source identity/configuration, technical connector capability,
validation and technical metadata discovery. Forbidden responsibility includes reading or
sampling business records, parsing document content, classification, enrichment, review,
catalog publication and any Layer 2 workflow.

Layer 1 may import foundation/shared public packages. It must not import another layer's domain,
application, repository, ORM or infrastructure. Inter-layer communication uses versioned public
contracts only.

The repository now has module-local M01/M02/M03 contracts, domain/application code, persistence,
routers, worker shells, migrations, and a partial PostgreSQL metadata adapter. These pieces are not
composed into `data_platform.bootstrap`: M01/M03 routers are unmounted, Layer 1 worker tasks are
unregistered, M03 HTTP handlers still return stub values, operational PostgreSQL/security/recovery
evidence is incomplete, and `LAYER1_IMPLEMENTED` remains `False`. See
`integration/layer1/layer1-operational-gap-report.md` for the P0 inventory. Do not claim CP03 or
Layer 1 completion from module-local tests.

