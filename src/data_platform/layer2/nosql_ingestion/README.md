# L2-M02 NoSQL Ingestion

L2-M02 owns MongoDB published-asset ingestion, lossless typed BSON envelopes, ingestion
checkpoints, drift observations and committed raw-batch retrieval. MongoDB Atlas is the only MVP
provider. The module neither normalizes documents nor writes Layer 3.

Implemented surfaces:

- strict public v1 raw-envelope, batch-reference/read, checkpoint and drift contracts;
- framework-free BSON, identity, binding, batch, drift and fenced-session rules;
- M01 command intake/dedupe, Layer 1 v2 keyset reader adapter and reference-only outcomes;
- M02-owned SQL metadata plus `l2m02_0001` migration;
- immutable content port with a development/checkpoint-only local adapter;
- explicit module-local composition and workers.

The global bootstrap remains intentionally unwired. Local composition requires the contract bridge,
runtime and checkpoint capability gates. The local content adapter is forbidden in production.
Live Atlas, live PostgreSQL and real broker acceptance remain evidence blockers; this README does
not mark CP-L2-01 PASS.
