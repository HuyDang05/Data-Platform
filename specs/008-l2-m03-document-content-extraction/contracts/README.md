# L2-M03 DRAFT contracts

These Phase 1 schemas freeze the M03 public boundary before implementation. They do not promote
M03, Layer 1 live Drive acceptance, CP-L2-01 or CP-L2-02.

| Artifact | Owner | Consumer | Purpose |
| --- | --- | --- | --- |
| `document-version-v1.schema.json` | L2-M03 | M04/downstream provenance | Sealed immutable document header |
| `citation-locator-v1.schema.json` | L2-M03 | M04/M06/audit | Structured PDF/DOCX/TXT source location |
| `document-element-v1.schema.json` | L2-M03 | M04 through M03 reader | Exact structural element and citation |
| `document-extraction-batch-reference-v1.schema.json` | L2-M03 | M01/M04 | Body-free sealed root artifact |
| `document-extraction-batch-read-request-v1.schema.json` | L2-M03 | M04 | Tenant/binding/checksum-bound retrieval |
| `document-extraction-page-v1.schema.json` | L2-M03 | M04 | Bounded elements from a sealed root only |
| `extraction-checkpoint-v1.schema.json` | L2-M03 | M01 recovery/M03 | Immutable format-aware resume position |

Examples under `examples/` validate with JSON Schema Draft 2020-12 plus format checking. Runtime
Pydantic contracts must match required fields, enums, union rules and `extra=forbid` behavior.

Compatibility rules:

- Strict `1.0`; unknown fields and unsupported majors fail closed.
- Identity/checksum material, exact text preservation, reading order, location discriminators,
  complete-only visibility or checkpoint positions require a new major.
- Optional provenance additions require a registered minor and shared fixtures.
- `DocumentVersionV1` and root/page contracts have only `COMPLETE`/`true`; no public partial v1.
- M01 receives only root/checkpoint/evidence references. Text is available only through the
  tenant-bound M03 reader after terminal seal.
- M03 accepts only the separately owned Layer 1 file-reader v2. These schemas do not define or
  silently amend that Layer 1 contract.
