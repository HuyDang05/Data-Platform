# F007 acceptance report

Publish metadata catalog and Layer 2 handoff. F007 does not execute Layer 2,
does not use OpenMetadata live as the default adapter, and does not embed
credentials in projection, ProcessingPlan, or outbox events.

## Fixture A (`ERP_DB.public.tbl_24`)

- Scenario: `f007-sql-e2e` (`tests/e2e/test_f007_publish_sql.py`)
- VERIFIED table enqueue → fake catalog Table + catalog_ref
- FQN uses tenant/source/schema/object, not display name
- ProcessingPlan READY with `STRUCTURED_EXTRACTION`

## Fixture F (ETag conflict)

- Scenario: `f007-etag-e2e` (`tests/e2e/test_f007_etag_conflict.py`)
- External ETag change → `CONFLICT` / `CATALOG_ETAG_CONFLICT`
- Catalog entity not overwritten; no `layer1.asset.published`

## Fixture G (catalog unavailable)

- Scenario: `f007-outage-e2e` (`tests/e2e/test_f007_catalog_outage.py`)
- Catalog 503 → `RETRYING` / `CATALOG_UNAVAILABLE`
- Verified annotations unchanged; no published event

## Boundary

Default catalog is `catalog.fake.v1`. 0 Layer 2 execute. P1 gold set: A, B, F, G.
Fixtures C-E (PDF/REST/MCP) remain P3 mapping-unsupported.

