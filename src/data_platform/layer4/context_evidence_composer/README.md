# L4-M07 Context & Evidence Composer

> **Current state (2026-11-26).** Composed for real use by `layer4/wiring/` when `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` is set
> (the module-local composition root still defaults to disabled). Used for every released answer.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

M07 owns deterministic, request-local composition of already PRE-authorized M03–M06 public
results. It publishes the DRAFT `compose-request.v1` and provisional `composed-context.v1`
contracts. The context is not client-safe until M08 POST review and M01 serialization.

The module is disabled by default. It owns no database, migration, cache, retry, retrieval,
hydration, RRF calculation, policy decision, API, or worker. All producer input crosses a strict
public V1 adapter; missing text, edge evidence, lineage, locator, policy, or POST acceptance remains
an explicit gap.

Validate with the focused commands in
`specs/024-l4-m07-context-evidence-composer/quickstart.md`. Enable only accepted producer versions
after CP00 and applicable CP02–CP06 evidence pass on one immutable SHA. Rollback is configuration
only: disable the builder and retain the safe `L4-M07-CAPABILITY-NOT-READY` outcome.
