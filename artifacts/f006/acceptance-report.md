# F006 acceptance report

HITL review and metadata enrichment. F006 does not classify, retrieve,
overwrite AnnotationProposal rows, or publish OpenMetadata.

## Fixture A (`ERP_DB.public.tbl_24`)

- Scenario: `f006-edits-e2e` (`tests/e2e/test_f006_approve_edits.py`)
- Action: `APPROVE_WITH_EDITS` on purpose with required reason
- Original proposal row unchanged
- Verified annotation uses the edited purpose
- `publish_eligible=true`

## Fixture G (optimistic lock)

- Scenario: `f006-concurrency-e2e` (`tests/e2e/test_f006_concurrency.py`)
- Stale `If-Match` returns `REVIEW_VERSION_CONFLICT`
- Winner decide persists; loser does not overwrite

## Boundary

0 OpenMetadata calls. 0 retrieve-on-decide. 0 auto-approve workers.
P1 gold set: A-G. Fixture H SLA worker is out of P1.

