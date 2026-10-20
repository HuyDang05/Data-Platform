# Management application user guide

The React development/preview application provides Dashboard, Connector Catalog, Sources, Assets,
Operations/Runs, Approvals and Audit. It is not yet the production default. Settings is
intentionally disabled.

Connector visibility does not imply availability. A source can be created only when the backend
returns `CREATE_SOURCE` in `allowed_actions`. Validation, discovery, review and publication are
explicit actions; refreshing a page never starts provider work.

`NEEDS_REVIEW` assets must be confirmed or marked `OUT_OF_SCOPE` with an actor, reason and audit
event. Only approved candidates containing eligible assets can be published. A successful publish
shows a receipt, manifest version and Layer 2 handoff state. Raw credentials, records and file
content are never displayed.

At the 2026-10-16 checkpoint all six thesis-core connectors are `BETA`/VIEW-only pending live
provider evidence. The source wizard therefore remains correctly locked in the default profile.
