# L4-M05 producer dependency decisions

| Dependency | Baseline | Required decision | Unlock test |
| --- | --- | --- | --- |
| M02 directive | Step drops family, target, allowlists, direction | Publish tagged directive | Exact mapping; no inference |
| CURRENT token/projection | Graph uses manifest checksum; M04 head token opaque/map empty | Full binding/attestation | Stale/revoked/mixed-version tests |
| Response binding | Result omits org/scope/selector/manifest | Producer guarantee/attestation | Tampered snapshot rejected publicly |
| Policy pushdown | Only org/scope/role/type/direction expressible | Total dimension mapping | Unsupported obligation zero calls |
| PINNED history | L3 request lacks reason/policy | L4 handoff carries permission/reason/audit | Missing reason zero-call; no fallback |
| Edge evidence | Write has evidence; public edge omits it | Relation lookup/public pointer | Exact ID/version/checksum resolution |
| Node artifact | Public node omits version | Version/attestation or incomplete identity | No guessed version |
| Cursor | Unsigned/incomplete; PATH ignores | Signed full context or disabled | Tamper/cross-context/PATH rejection |
| DENIED | Authorization may raise exception | Normalize public denial | No leak/NO_MATCH conversion |
| Real graph | L3-CP05 BLOCKED | Neo4j/M04/paths/isolation/recovery/latency/SHA | CP05 and L4-CP04 bundle |

Until accepted, composition exposes M05 as not ready and fakes remain local candidate only.
