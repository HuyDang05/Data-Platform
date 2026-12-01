# L4-M07 producer dependency ledger

| ID | Dependency/gap | Owner | Closed when | M07 behavior while open |
| --- | --- | --- | --- | --- |
| D-01 | Single RRF owner | M04/M07 | Current M04 proof accepted by consumer tests | Resolved: validate/preserve M04 proof; never re-fuse |
| D-02 | Semantic text/locator hydration | M04 with M06/L3 | Versioned public masked-content/locator contract accepted | Keep pointer-only; no quotation/fact promotion |
| D-03 | Graph edge evidence | L3-M03/M05 | Exact relation evidence refs are public and tested | Relation assertion unsupported; node evidence cannot substitute |
| D-04 | Selector/locator/claim lineage authority | L3-M04/M06 | Typed refs, selector enforcement and real locators pass producer tests | Use returned verified fields/gaps only; no inference |
| D-05 | Canonical M08 context | M08/M01 | One accepted server-owned policy/scope/obligation contract or lossless mapping exists | Capability disabled/fail closed |
| D-06 | M07 POST/M01 handoff | M07/M08/M01 | Context schema and final status recalculation/mask tests pass | Output remains provisional; runtime disabled |
| D-07 | Claim-specific link registry | M06/M07 | Versioned mandatory/optional link profile accepted | Unknown claim/profile fails closed |
| D-08 | Real same-SHA evidence | Integration owners | Applicable CP02-CP06 real producer/store/security/performance lanes pass on one SHA | Local candidate only; no checkpoint promotion |

No dependency permits direct storage access, private imports, guessed evidence, contract shims or
changes to producer modules within the M07 feature.

## Implementation candidate status — 2026-11-22

The candidate implements strict V1 DTOs, deterministic domain/application logic, public-result
adapters, a disabled-by-default facade, and local verification. D-01 is covered by executable
no-refusion tests. D-02 through D-08 remain open and no adapter, fixture, registration entry, or
passing local test is treated as producer acceptance. The CP00–CP06 evidence records contain the
exact local results and remaining gates.
