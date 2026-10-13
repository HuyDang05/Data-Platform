# Canonical Layer 1 specifications

The feature-first specifications were removed from the active tree and remain recoverable at
`pre-architecture-reset-c6713968`. The reset itself implemented no Layer 1 module; subsequent
module-first cycles have populated the three canonical specification directories below.

Canonical identifiers, in dependency order:

1. `001-l1-m01-source-registry`
2. `002-l1-m02-connector-adapters`
3. `003-l1-m03-validation-discovery`

The modules are currently module-local/incomplete. Unchecked tasks and operational gaps are listed
in `integration/layer1/layer1-operational-gap-report.md`. Do not create provider-, route-, or
checkpoint-level specifications, and do not infer global activation or checkpoint completion from
the presence of `spec.md`, `plan.md`, or `tasks.md`.

