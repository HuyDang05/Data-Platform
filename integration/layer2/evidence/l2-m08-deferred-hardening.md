# L2-M08 deferred hardening ownership

| Deferred gate | Owner | Exit evidence |
| --- | --- | --- |
| Fresh/current PostgreSQL migration and competing reviewer/head CAS | Layer 2 persistence/operator | non-skipped CI against supported PostgreSQL with transaction traces |
| Live broker outbox/inbox crash and redelivery | Platform messaging + M08 | failpoint run proving one logical decision/event/publication |
| Encrypted object store and KMS rotation | Layer 2 publication adapter/operator | plaintext checksum/size proof after decrypt plus lifecycle propagation |
| Real Layer 3 final-publication consumer | Layer 3 owner | V3 consumer contract, exact receipt set and revoke/supersede acknowledgement |
| Full load, chaos and SLO | Performance/SRE | 100-concurrent P95/P99, 1→4 worker scaling, bounded memory and recovery report |
| OCR acceptance | M03 owner | OCR-specific extraction/lineage evidence consumed by M08 rules |
| Retrieval readiness and vector index | Future Layer 3 retrieval owner | accepted manifest consumer; M07/M08 must not claim index ownership |

These items are intentionally not represented by fake, skipped or local in-memory results. Until
their exit evidence exists, CP-L2-04 remains IN PROGRESS and publication environment kind must not be
reported as `LAYER3`.
