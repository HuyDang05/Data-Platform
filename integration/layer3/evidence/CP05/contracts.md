# CP05 contract evidence

Local contract result: PASS; maturity remains DRAFT.

- M05 V2 accepts L3-M03 additively and the producer test proves relation endpoints resolve to
  typed snapshots from the exact same page/batch. Existing L3-M01 remains accepted.
- M06 V1 accepts L3-M03 additively and rejects `ALL`; accepted-only pages reject non-accepted
  refs. Existing L3-M01 remains accepted.
- Five DRAFT JSON Schema files parse, and strict Python contracts reject undeclared fields,
  invalid query bounds, incomplete endpoints, invalid visibility result shapes, and active
  unapproved mappings.

Commands:

`pytest --no-cov -q tests/layer2/contract/entity_resolution/test_l3_graph_reader.py tests/layer2/contract/semantic_enrichment/test_l3_graph_reader.py tests/layer3/contract/knowledge_graph`

Result is part of the 26-test focused PASS. Activation is blocked by owner acceptance and CP02.
