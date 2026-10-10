# Layer 1 — Integration & Connector

Status: **NOT_IMPLEMENTED**.

Layer 1 will contain exactly three module ownership boundaries:

1. L1-M01 — Source Registry & Connection Configuration.
2. L1-M02 — Connector & Protocol Adapters.
3. L1-M03 — Connection Validation & Source Discovery.

Allowed responsibility is source identity/configuration, technical connector capability,
validation and technical metadata discovery. Forbidden responsibility includes reading or
sampling business records, parsing document content, classification, enrichment, review,
catalog publication and any Layer 2 workflow.

Layer 1 may import foundation/shared public packages. It must not import another layer's
domain, application, repository, ORM or infrastructure. Inter-layer communication will use
versioned public contracts only. This baseline intentionally provides no route, worker,
service, model, adapter implementation or fake-success path.

