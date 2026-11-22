# Traceability: L4-M06 Metadata & Lineage Retriever

| Requirement group | Implemented surface | Automated verification | Evidence/status |
|---|---|---|---|
| FR01-FR07 snapshot authority | `application/resolve_snapshot.py`, `application/revalidate_snapshot.py`, authority V1 | unit authority/revalidation and snapshot-race suites | CP00 pre-gate; CP02 BLOCKED |
| FR08-FR09 catalog | `application/read_catalog.py`, catalog adapter, execution/result V1 | catalog unit/security suites | CP00 pre-gate; CP06 BLOCKED |
| FR10-FR18 evidence chains | typed reference, lineage and completeness domain; `trace_lineage.py` | domain plus PDF/Mongo/vector/graph integration candidates | CP02/CP05 BLOCKED |
| FR19-FR20 bounded traversal | execution budget/state and disabled cursor profile | bounds, cycle and isolation suites | CP02/CP05 BLOCKED |
| FR21-FR23 failure semantics | closed domain/public statuses and safe errors | resilience, dependency and REQUIRED/OPTIONAL suites | CP02/CP05 BLOCKED |
| FR24 response revalidation | `application/revalidate_snapshot.py` and disabled composition | head/policy/revoke race candidates | CP02/CP06 BLOCKED |
| FR25-FR29 architecture/security/versioning | strict DTOs, ports, adapters, capability-disabled composition | contract, architecture, redaction and composition suites | CP00 pre-gate; CP06 BLOCKED |
| FR30 assertion support | claim completeness and M07 instruction | `test_cp02_cp05_local_candidates.py` plus gap suites | CP05 BLOCKED |

Success criteria SC-01..SC-09 are discharged only by the corresponding automated and real-store evidence. The design artifacts establish the target and cannot change checkpoint status.

Evidence paths: `integration/layer4/evidence/CP00/l4-m06-contract-matrix.md`, `CP02/l4-m06-lineage-flow.md`, `CP05/l4-m06-compound-evidence.md`, and `CP06/l4-m06-real-stores-and-performance.md`. Local tests satisfy implementation pre-gates only; SC08-SC09 remain blocked.
