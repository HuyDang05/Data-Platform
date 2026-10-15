# Research: L5-M01 Operational Composition

## Decisions

### Browser boundary

**Decision**: Mount only L5-M01 as the browser management surface; module APIs remain test/internal.
**Rationale**: Centralizes authorization, redaction, error and aggregation semantics.
**Rejected**: Mounting M01/M03 directly would expose transport drift and bypass gateway guards.

### Durable execution

**Decision**: Request transactions persist QUEUED run plus receipt before concrete Celery wake-up;
workers claim and update the same M03 rows with bounded attempts/deadlines.
**Rationale**: Survives browser/API restart and supports redelivery/cancellation.
**Rejected**: Existing synchronous provider call from request handler.

### Provider availability

**Decision**: Production composition contains no deterministic fake. Missing conformance yields an
explicit unavailable decision; deterministic connectors exist only in integration tests.

### Migration/readiness

**Decision**: Run Foundation then Layer 1 migration runners and check both namespace heads.
Layer 1 version-table schema is `layer1_integration`, matching Alembic configuration.

### Ownership

**Decision**: Typed L5 ports/facades expose public DTO dictionaries/models; no repository, ORM row,
or generic getattr forwarding crosses module boundaries.
