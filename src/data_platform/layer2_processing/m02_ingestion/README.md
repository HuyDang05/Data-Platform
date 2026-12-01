# L2-M02 Database, API & MCP Ingestion

M02 ingests structured records for a published Layer 1 asset into immutable, checksum-bound raw
envelopes. Its boundary covers databases, REST/OpenAPI and read-only MCP; **MongoDB Atlas is the only
implemented route**. PostgreSQL, REST/OpenAPI and MCP routes are `PLANNED_NOT_IMPLEMENTED` and fail
before any provider I/O with `L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED` (no fallback or fake route).
M02 does not parse files, normalize values or interpret business meaning.

## Step

Driven by an M01 `INGEST_RECORDS` step command (queue `layer2.m02.nosql-ingestion.v1`):

1. `ConsumeStep` dedupes the command and opens a fenced ingestion session.
2. `IngestNextBatch` reads the next keyset page through Layer 1's public
   `StructuredAssetReadRequestV2` / `StructuredBatchV2` (`infrastructure/layer1_reader.py`); at most
   `max_records = 500` records per batch (policy bound 1-1000). Credentials resolve inside Layer 1.
3. Each record becomes a `RawEnvelopeV1`: canonical BSON → JSON value encoding
   (`domain/bson_values.py`, `infrastructure/bson_codec.py`), a stable identity binding (MongoDB
   `_id`), and a content checksum.
4. `CommitBatch` writes the envelope content to the encrypted object store and the batch reference,
   checkpoint and drift observations (`domain/drift.py`: `FIELD_ADDED`, `FIELD_REMOVED`, `TYPE_CHANGED`, `MIXED_SHAPE`) to
   PostgreSQL in one unit of work; heartbeats renew the M01 lease.
5. `TerminalizeCollection` seals the collection and reports the output references to M01.

Recovery (`RecoverIngestion`) resumes from the last committed checkpoint; a committed batch is never
rewritten.

## Public surface

`public/v1`: raw envelopes, batch/collection references, checkpoints, drift, capabilities, and the
readers `read_raw_batch` / `read_raw_collection` (resolve a reference to its committed envelopes).
M04 consumes envelopes only through these readers.

## Storage

Envelope content: encrypted object store (development: `DATA_PLATFORM_LAYER2_CONTENT_ROOT`; the
local adapter is rejected by the production profile). Metadata: `layer2_processing.m02_*`
(migration `l2m02_0001`).

Thesis dataset: 10 MongoDB collections (`carts`, `channel_customers`, `order_events`, `orders`,
`payments`, `product_listings`, `promotions`, `return_requests`, `shipments`, `tickets`),
57 360 records.
