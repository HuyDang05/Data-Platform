# L4-M01 contract candidates

These contracts are DRAFT planning artifacts for L4-M01 at source baseline
`d6b22672ce6507909dcd849433b5f59c9a441020`. Schema validity or a passing local fixture does not
publish the contract, enable a capability or mark a checkpoint PASS.

Owned candidates:

- `knowledge-query-v1.schema.json` - logical request shared by every future transport;
- `governed-knowledge-response-v1.schema.json` - governed status, typed result and evidence envelope;
- `safe-error-v1.schema.json` - M01 specialization of the shared error-envelope semantics;
- `audit-metadata-v1.schema.json` - allowlisted metadata only;
- `knowledge-capability-v1.schema.json` - truthful per-modality readiness projection;
- `openapi-knowledge-v1.yaml` - proposed REST adapter, initially query and capability reads only.

Compatibility rules:

- reject undeclared fields and unknown major/schema versions;
- additive optional V1 fields require schema/runtime/consumer parity tests;
- changed meaning for status, policy, score, locator, cursor binding or evidence association requires
  a new major version and migration/compatibility decision;
- examples use synthetic identifiers and contain no token, query secret or real business data.

Runtime validators and negative fixtures are mandatory for invariants JSON Schema cannot fully
prove: UTF-8 byte counts, query mode/payload compatibility, PINNED pins matching scope keys exactly,
unique snapshot scopes, status/result cardinality, cross-array result/evidence/citation references,
line/span ordering and masked-value non-reappearance.
