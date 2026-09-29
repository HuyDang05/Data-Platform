# F009 acceptance report

PostgreSQL extraction, deterministic customer normalization, and quality
gates for Layer 2. F009 does not assign ProcessingRun `SUCCEEDED`, does not
perform entity resolution or Layer 3 extraction, and does not POST create-run.

## `valid-customer-batches` (AC-003, AC-006)

- Scenario: `f009-valid-customer-e2e` (`tests/e2e/test_f009_extract.py`)
- 10 gold `public.customer` rows, batch_size 3, 4 keyset batches, 0 `SELECT *`
- 0 CRM mutation; Layer 2 binding `layer2_customer_reader`

## `e2e-from-f007` (AC-010, AC-018, AC-024)

- Scenario: `f009-f007-handoff-e2e` (`tests/e2e/test_f009_f007_handoff.py`)
- F007 publication → F008 QUEUED → F009 `READY_FOR_ENTITY_RESOLUTION`
- One normalized dataset, one quality report, one structured manifest
- Artifact checksums match object store; snapshot marker is consistent

## Boundary

P1 gold set is listed in `infra/fixtures/structured/gold-expectations.json`.
Queues `layer2.intake.v1` and `layer2.structured.v1`. Migration head `f009_0002`.
GET status/quality-report are tenant-scoped summaries. No Polars/Pandera/Kafka.

