# Intended after-state

The reset baseline is a foundation application with health, diagnostic smoke, audit,
redaction, safe configuration, PostgreSQL migration and Celery/Redis support. Layer 1 exists
only as a module-first ownership skeleton. Layer 2 has no active package, migration, worker or
route. The Control Plane web application is reserved in architecture documentation and is not
scaffolded.

The active public runtime contract is limited to foundation health/smoke behavior. The six
future Layer 1 contract names are registered as DRAFT documentation only. Empty Layer 1
directories state their owner, allowed/forbidden responsibility and import rules; they must
not contain placeholder services, fake success paths or speculative data models.

Verification evidence and any deferred external gates are recorded in
`architecture-reset-report.md`.
