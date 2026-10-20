# Management application user guide

The React application currently enables Dashboard, Connector Catalog and the Sources list against
the canonical production composition. Source creation/detail, Assets, Operations/Runs, Approvals,
Audit and Settings are intentionally disabled until their backend projections and commands are
composed. Direct navigation to those reserved routes shows an unavailable state and does not call
an unsupported API.

Connector visibility does not imply availability. A source can be created only when the backend
returns `CREATE_SOURCE` in `allowed_actions`. Validation, discovery, review and publication are
explicit actions; refreshing a page never starts provider work.

`NEEDS_REVIEW` assets must be confirmed or marked `OUT_OF_SCOPE` with an actor, reason and audit
event. Only approved candidates containing eligible assets can be published. A successful publish
shows a receipt, manifest version and Layer 2 handoff state. Raw credentials, records and file
content are never displayed.

At the 2026-10-16 checkpoint all six thesis-core connectors are `BETA`/VIEW-only pending live
provider evidence. The source wizard therefore remains correctly locked in the default profile.

The richer operational pages remain implemented as transition/reference UI and are exercised by
the preview manager. They are not claimed as production-ready or exposed through production
navigation while L1-M03 is absent from the canonical runtime composition.
