# L4-M01 V1 contracts

These contracts are accepted as the local CP00 V1 baseline by Huy on 2026-11-23. Acceptance fixes
their compatibility rules and permits CP01 implementation; it does not by itself enable a runtime
capability or prove CP02/CP06 integration readiness.

Owned contracts:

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
