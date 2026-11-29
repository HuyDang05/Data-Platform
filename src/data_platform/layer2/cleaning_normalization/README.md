# L2-M04 Data Cleaning & Normalization

M04 turns committed M02 raw envelopes and sealed M03 extractions into normalized, evidence-bound
outputs under exact, checksum-pinned policies. It never calls an LLM, never imputes or guesses a
value, never merges entities across sources and never writes Layer 3.

## What it produces

* **Records** (from M02): one normalized output per record. Each field gets a closed state —
  `VALID`, `MISSING`, `EXPLICIT_NULL`, `EMPTY` (zero-length / whitespace-only), `UNKNOWN`, `INVALID`,
  `REDACTED` — and, when valid, a normalized value by kind: identifiers (e.g. customer codes),
  e-mail, phone (`phonenumbers`), instants (ISO-8601 with offset), money, integers, enums, booleans,
  arrays and structures. Rules come from the commerce mapping policy of the collection
  (`infrastructure/commerce_mappings.py`, version 1.0, one policy per collection of the thesis
  dataset; `MappingPolicyV1` / `MappingRuleV1`). Unknown and redacted tokens are policy-defined.
* **Documents** (from M03): normalized elements (`HEADING`, `PARAGRAPH`, `LIST_ITEM`, `TABLE_ROW`,
  `CELL`, `CODE_BLOCK`, `JSON_BLOCK`, …) with reading order, heading path, classification
  (`PUBLIC` / `INTERNAL` / `CONFIDENTIAL` / `RESTRICTED`) and the citation back to the M03 element.
* **Observations and lineage**: schema-drift observations against the stored schema baseline,
  duplicate groups (`domain/duplicates.py`), lineage edges and transformation events per value
  (`l2c_0001`, `l2c_0002`).

Batches are sealed and exposed only as terminal, checksum-bound pages.

## Step

Queue `layer2.m04.normalization.v1` (recovery: `layer2.m04.recovery.v1`): `ConsumeStep` →
`ResolveInput` (exact M02/M03 reference through their public readers) → `NormalizeNextUnit` (engine
`domain/engine.py`, normalizers in `infrastructure/normalizers/`) → `SealBatch` → report to M01.
Normalization policies and assignments are persisted (`l2w2_0001`) and managed from the console
(read-only policies in Policy Center, `/governance/policies?policy=m04`; normalization summary in the Run detail "Output" tab).

## Public surface

* `public/v1`: outputs, values, lineage, observations, policies and `read_normalized_page`
  (normalized record pages; used by M05, M06 and M08).
* `public/v2`: `ChunkingInputPageV2` (ordered document elements with text, role, heading path and
  evidence identity; used by M06, M07 and M08) and exact evidence resolution (`resolve_evidence_v2`).

## Storage

Normalized content: encrypted object store; `m04_batch_pages` rows hold checksum-verified pointers
(older runtimes stored pages inline; the one-time converter was removed after the 29/11 data reset). Metadata and lineage: `layer2_processing.m04_*` and the lineage tables.
