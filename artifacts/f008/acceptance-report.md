# F008 acceptance report

Layer 2 intake bootstrap. Consume public `layer1.asset.published` v1.0,
validate ProcessingPlan READY/VERIFIED, queue `STRUCTURED_EXTRACTION`.
F008 does not extract data, query CRM, create runs via POST, or add Kafka.

## `valid-sql-ready` (AC-001)

- Scenario: `f008-valid-sql-e2e` (`tests/e2e/test_f008_valid_intake.py`)
- One QUEUED run, one snapshot, same correlation_id, 0 source adapters

## `e2e-from-f007` (AC-015)

- Scenario: `f008-f007-handoff-e2e` (`tests/e2e/test_f008_f007_handoff.py`)
- F007 gold SQL Fixture A outbox → Celery task name `data_platform.layer2.intake`
- Public event boundary only; Layer 1 does not import Layer 2

## Boundary

P1 gold set is listed in `infra/fixtures/intake/gold-expectations.json`.
Queue `layer2.intake.v1`. GET run status is tenant-scoped. No extraction.

