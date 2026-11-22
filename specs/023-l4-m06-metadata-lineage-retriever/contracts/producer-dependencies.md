# Producer dependencies and unlock tests

Baseline: local and remote `main` at `97f1409830dd8419acde56b6631a02ec7e8a22a2`. Every row is a runtime blocker until the named producer publishes a versioned public contract and its unlock test passes against real adapters where stated.

| ID | Required producer capability | Current baseline | Owner | Unlock test |
|---|---|---|---|---|
| D-01 | CURRENT returns exact manifest, COMPLETED receipt, serving eligibility, revoke state, head token and projection versions. | Head V1 is DRAFT and does not attest the complete tuple. | L3-M04 | Real Postgres race: incomplete/revoked/replaced receipt never yields an admitted binding. |
| D-02 | PINNED verifies exact manifest/checksum, historical eligibility and history reason without CURRENT fallback. | No public operation. | L3-M04, L4-M08 | Valid, stale, revoked and denied historical fixtures produce distinct closed statuses. |
| D-03 | Catalog page enforces every authorized filter before read/count/limit. | No public catalog query. | L3-M04, L4-M08 | Denied-first-page and catalog-only tests leak zero item, title, count or cursor. |
| D-04 | Lineage honors selector, `max_edges`, limit and binding; returns nodes and edges. | V1 ignores selector/`max_edges` and omits nodes. | L3-M04 | Same anchor across v1/v2 never mixes; traversal stops at every bound. |
| D-05 | Resolver accepts relation, document-element and citation typed anchors with exact versions/checksums. | Anchor vocabulary is incomplete. | L3-M04 and upstream producers | Each supported type resolves exactly; missing/unknown type fails without guessing. |
| D-06 | Producer exposes sufficient required-link facts for claim-specific completeness. | Generic lineage cannot prove completeness. | L3-M04, L4-M07 | Node evidence without required edge evidence is PARTIAL and cannot support an assertion. |
| D-07 | Public fields hydrate exact locator/source/run values and explicit absence. | Locator fields are not publicly hydrated. | L3-M04 and upstream producers | PDF and Mongo fixtures distinguish PRESENT, NOT_PROVIDED and NOT_APPLICABLE. |
| D-08 | Response-time binding and policy revalidation detects revoke/replacement/policy drift. | No public revalidation operation. | L3-M04, L4-M08 | Mid-flight revoke or policy change returns retry/deny and releases no required result. |
| D-09 | Continuation cursor binds full authorization and snapshot context. | Cursor binds only organization/kind/position. | L3-M04, L4-M01, L4-M08 | Cross-principal/purpose/policy/filter/selector replay is rejected; until then cursor is disabled. |
| D-10 | Capability/version negotiation is public and fail-closed. | All relevant L3 contracts remain DRAFT; CP00/CP02-CP06 are not passed. | L3-M04, integration owners | Unsupported version/capability returns NOT_READY before any store read. |

No internal table, ORM object or unversioned DTO may be used to bypass these rows.
