# Salvage candidates from the superseded implementation

This is an evidence index, not permission to copy code into the new modules. Every candidate
must be re-evaluated against the future module spec, contract maturity, ownership and tests.
The canonical source for recovery is tag `pre-architecture-reset-c6713968`.

| Candidate knowledge | Likely future owner | Why it may be useful | Mandatory rework before reuse |
| --- | --- | --- | --- |
| Source identity, lifecycle and immutable configuration concepts | L1-M01 | Existing domain code demonstrates validation and optimistic versioning. | Replace legacy source types and contracts; model the six canonical source types and config-version ownership from the new spec. |
| Credential-reference validation and secret-file safety | Foundation/L1-M01 port | Least-privilege and no-raw-secret rules remain valid. | Remove provider-specific/local-demo assumptions and define the port in the owning module. |
| Connector registry and PostgreSQL technical introspection | L1-M02/L1-M03 | Shows adapter isolation and metadata-only SQL inspection. | Split protocol adapter from discovery, prohibit business rows, and conform to new adapter descriptors/read-reference contracts. |
| Object-store metadata listing | L1-M02/L1-M03 | Listing key, size, version/checksum and MIME metadata aligns with technical discovery. | Replace `PDF_COLLECTION` with `S3_COMPATIBLE`; remove PDF inspection/content logic. |
| OpenAPI reference resolution and safe metadata fetch rules | L1-M02/L1-M03 | Local-reference and allowlist handling can inform REST/OpenAPI discovery. | Re-specify SSRF/egress rules and ensure discovery never invokes business operations. |
| MCP capability identity normalization and read-only policy ideas | L1-M02/L1-M03 | Capability negotiation/schema capture remains relevant. | Replace the legacy `SourceType.MCP` surface with `MCP_SERVER`; align with the future adapter contract. |
| Metadata canonicalization, fingerprint and structural diff algorithms | L1-M03 | Deterministic fingerprints and explicit change types are required by manifests. | Rebuild around `SourceManifestV1`; do not retain legacy asset/catalog models. |
| Foundation health, smoke, audit, redaction, idempotency and migration harness | Foundation/shared | These are neutral operational capabilities with passing focused tests. | Remove all feature queue names, CRM/provider settings, special route handling and Layer 1/2 migration heads. |
| PDF/DOCX parsing, chunking and context retrieval | Future L2-M03/L2-M07/L4 | Algorithms and fixtures may inform later research. | Do not port during reset or Layer 1 work; new contracts, evidence and ownership are required. |
| Classification, review and publication logic | Future L2-M06/L2-M08/L5/L3 | State-machine and evidence lessons may be reusable. | Never reactivate under Layer 1; replace old proposal/review/catalog contracts through future specs. |
| Intake, workflow snapshot, keyset extraction, normalization and quality logic | Future L2-M01/M02/M04/M08 | Characterization data may help design the eight new Layer 2 modules. | The old `ProcessingPlan` handoff is forbidden; no code is carried into this baseline. |

## Explicit non-salvage decisions

- The versioned `/api/v2`-`/api/v7` runtime and compatibility shims are obsolete.
- `ProcessingPlan`, `ProcessingPlanView`, `layer1.asset.published`, catalog projection,
  classification, review and document-context contracts are not migration foundations.
- Old migration files are historical evidence only; renaming revisions or tables would hide
  an incompatible ownership change.
- Old acceptance reports and provider/business fixtures are not copied into a legacy folder.

