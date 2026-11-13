# Layer 1 — Integration & Connector

Status: **IMPLEMENTED / CAPABILITY-GATED / LIVE ACCEPTANCE PENDING**.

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

The repository has executable M01/M02/M03 contracts, domain/application code, persistence,
routers, workers, migrations, management projections and provider runtime factories. Composition
is capability-gated: a connector can be visible without being enabled for source creation or live
execution. MongoDB and Google Drive have exact adapter bindings; other connector states come from
the runtime catalog. Production completion still requires owner-supplied provider, restart,
security and recovery evidence. Historical P0 inventories under `integration/layer1` describe the
state at their recorded checkpoint and are not the current implementation status.

