# Data Model: L4-M08 Access Policy Enforcement

All records are immutable, strict V1 values. Unknown enum values or fields fail validation. No record
below is a database entity; persistence and policy administration remain outside M08.

## Value objects

### VerifiedPrincipal

- `principal_id`, `organization_id`: opaque server-issued identifiers.
- `roles`, `scopes`: normalized finite sets used only as policy inputs.
- `authentication_method`, `verified_at`: server-bound provenance.
- Invariant: no request body/header field may create or widen this value.

### RequestAttempt

- `request_id`, `attempt_id`, `attempt_number` (`0..1`), `correlation_id`.
- `started_at`, `deadline_at`, `transport`, `requested_mode`, `purpose`.
- Invariant: all contexts, proofs, hits, POST and audit records bind to the same attempt.

### TypedGrantSet

- Finite allowlists: scopes, modes, asset IDs, source IDs, classifications and field IDs.
- Versioned references: row rules, mask methods and historical-access reason requirements.
- Invariant: canonical intersection can only preserve or narrow authority.

### RedactionAction

- `target_id`, normalized RFC 6901 `pointer`, action `MASK|DROP`, `method_ref`, `required`.
- Invariant: pointer resolves to exactly one legal target; the action comes from the policy snapshot.

## Aggregate records

### PolicySnapshotV1

| Field group | Contents |
|---|---|
| Identity | `policy_id`, monotonic `revision`, canonical `checksum` |
| Authority | organization, effectivity interval, `active`, optional `revoked_at` |
| Evaluation | ordered rules, typed grants, obligations, mask/row method refs |
| Provenance | owner contract version and source kind (`OWNER|POC_FIXTURE`) |

Invariants: checksum covers the canonical authority payload; current time is within effectivity;
inactive/revoked/unknown semantics deny; PoC source can never claim real-gate readiness.

### PolicyDecisionV1

- `decision`: `DENY|ALLOW|ALLOW_WITH_MASKING`.
- Policy identity/checksum, request/attempt binding, bounded `reason_code`.
- Effective typed grants and ordered obligations for allow outcomes.
- Invariant: DENY contains no context or downstream authority.

### AuthorizedQueryContextV1

- Principal/org/purpose/request/attempt/policy bindings.
- Effective filters, scope/profile/mode grants, pin constraints and obligations.
- `issued_at`, `deadline_at`, canonical `context_fingerprint`.
- Invariants: server-issued after allow only; immutable; fingerprint covers every authority-bearing
  field; replay under another request, attempt, principal, purpose, pin or policy is invalid.

### FilterCapabilityProofV1

- Producer/module, producer contract version/checksum, context fingerprint.
- Dimension, semantic version and stage (`PRE_LIMIT|PRE_TOP_K|PRE_PATH`).
- Status `SUPPORTED|UNSUPPORTED|NOT_READY` and safe reason.
- Invariant: every mandatory dimension has one matching supported proof before producer dispatch.

### HitDescriptorV1 and HitPolicyDecisionV1

- Descriptor: hit ID, producer, org, scope, manifest/pin, artifact/checksum, membership,
  classification, source/asset/field metadata, context fingerprint; no protected payload.
- Decision: `ALLOW|DENY`, bounded reason and descriptor fingerprint.
- Invariant: a denied or malformed hit never enters M07 and never changes count/rank/topology.

### PostEnforcementResultV1

- Input and output fingerprints, M07 contract/checksum, policy/context binding.
- Final status, transformed response, ordered action receipts, removed-support IDs and leak-scan
  result.
- Invariants: input is never mutated; all addresses resolve and are covered; actions are deterministic
  deepest-first; required support removal prohibits `ANSWERED`; success authorizes no release by itself.

### RevalidationResultV1

- Policy observed revision/checksum/state; per-pin authority result.
- Outcome `RELEASE|RETRY_WHOLE_REQUEST|DENY`; bounded reason and observed time.
- Invariants: RETRY does not carry releasable output; at most one retry; PINNED never becomes CURRENT;
  unverifiable/revoked authority denies.

### SafeAuditProjectionV1

- Request/attempt/correlation IDs; principal and org opaque IDs; policy version/checksum;
  decision/outcome; producer IDs; action and hit counts; safe reason codes; coarse timing buckets.
- Invariant: allowlist only; no raw queries, protected content, rules, predicates, PII, credentials,
  topology, endpoint or DSN. Audit viewing is separately authorized.

## Relationships

```text
VerifiedPrincipal + RequestAttempt + PolicySnapshot
        │
        └──> PolicyDecision ──allow──> AuthorizedQueryContext
                                      │
                         ┌────────────┼─────────────┐
                         v            v             v
                 CapabilityProof  HitDecision  M07 provisional output
                         │            │             │
                         └────────────┴──────> PostEnforcementResult
                                                     │
                              latest policy + pins ──┴─> RevalidationResult
                                                               │
                                            RELEASE only ──────┴─> M01 response
```

## State transitions

```text
RECEIVED
  -> PRE_DENIED (terminal, zero prohibited calls)
  -> AUTHORIZED
       -> CAPABILITY_BLOCKED (terminal for modality, zero affected producer calls)
       -> DISPATCHED -> HITS_CHECKED -> COMPOSED_PROVISIONAL -> POST_PROTECTED
            -> REVALIDATED_RELEASE
            -> RETRY_REQUESTED -> new immutable attempt (once)
            -> REVALIDATED_DENY (terminal)
```

No transition may move from DENY to ALLOW, restore removed support, reuse an old context in a new
attempt, or release directly from M07/POST without final revalidation.

## Bounds and deterministic ordering

- 1-4 scopes; at most 100 identifiers per filter dimension/field rule.
- At most 64 obligations, 20 capability proofs, 500 hit decisions and 5,000 redaction actions.
- Sets are canonicalized by normalized lexical order before hashing.
- POST action order is target, pointer depth descending, pointer lexical order, action precedence
  `DROP` before `MASK`; conflicts fail closed rather than choosing implicitly.
