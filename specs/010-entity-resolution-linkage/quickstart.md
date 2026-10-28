# Quickstart Validation — L2-M05 Entity Resolution & Record Linkage

This is the planned validation path. It does not claim implementation, published M08 review
contracts, production activation or CP-L2-03 completion.

## Planned reproducible gate

From the repository root with Python 3.12.11 and the locked development environment:

```powershell
python -m pytest tests/layer2/contract/entity_resolution -q
python -m pytest tests/layer2/unit/entity_resolution -q
python -m pytest tests/layer2/integration/entity_resolution -q
python -m pytest tests/layer2/security/entity_resolution tests/layer2/performance/entity_resolution -q
python -m pytest tests/layer2/e2e/checkpoints -k "m05 or cp_l2_03" -q
python -m pytest tests/architecture/test_boundaries.py tests/layer2/test_foundation.py -q
```

Expected: all selected tests pass; Layer 2 has one migration head at `l2m05_0001`; same immutable
input/policy/review roots create one semantic effect; no local fixture marks CP-L2-02/03/04 PASS.

## 1. Contract and owner-boundary gate

1. Validate every `contracts/*.schema.json` as Draft 2020-12 and every example against its branch.
2. Prove M01 `RESOLVE_ENTITIES` command and reference-only status compatibility.
3. Prove generic artifact → M04 terminal reference resolution with exact organization/artifact/root/
   checksum and complete-only page reads.
4. Treat `review-outcome-input-v1` as a fixture oracle only. Production review application must
   remain disabled until an M08-owned public contract exists.
5. Mutate tenant, member version, citation, policy, feature/conflict/threshold checksum, review
   binding, cursor and terminal root; every mutation fails closed or changes semantic identity.

## 2. Blocking, feature and decision matrix

Use MongoDB-derived customer/order/ticket records and PDF/DOCX/TXT mentions. Cover exact customer
identifier, normalized email/phone, order/ticket number, typed foreign reference, composite name/
address and mention blocks. Assert deterministic union/dedupe/ranking and limits at bound−1/bound/
bound+1.

For every feature, verify closed availability and integer contribution. Run score boundaries at
review−1/review/review+1 and auto−1/auto/auto+1. Fatal conflicts always produce `NO_LINK`;
reviewable conflicts cap `NEEDS_REVIEW`; name/address/LLM-only evidence never auto-links.

## 3. Entity, correction and transition matrix

1. Create singleton entity for unmatched record; keep unlinked mention independently addressable.
2. Add an eligible member and verify deterministic survivorship/source attribution.
3. Correct a member and prove new member/candidate/decision/snapshot versions without rewrite.
4. Apply exact-version rejection; mutate one binding and prove it is stale.
5. Review-gate established-cluster merge and all splits. Verify deterministic anchor, membership
   conservation, cluster-wide conflicts, acyclic supersession and one active head.
6. Exceed impact bounds and prove quarantine with zero partial mutation.

## 4. Gold calibration and held-out evaluation

Split by gold entity cluster, stratified by entity/source/document/time segment. Tune only on
calibration fixture, freeze policy, then run held-out once. Record candidate recall and exact
TP/FP/TN/FN; derive pairwise precision/recall/F1, false merge/split, cluster incidence and combined
auto-link+review recall. Verify exact counts/denominators/checksums on repeat.

Promotion requires each segment to meet the immutable gate in `research.md`; insufficient samples
stay review-only. Specifically verify that 0.90/0.70 alone never enables auto-link.

## 5. Recovery, persistence and visibility

Fault-inject before/after work freeze, candidate receipt, feature vector, decision, review binding,
multi-head transition, checkpoint, seal and acknowledgement. Resume exact work root and assert no
duplicate candidate/decision/membership/relation. Concurrent cluster changes must cause stale CAS
recompute, not blind retry. Public reads return nothing complete before terminal seal.

Upgrade empty and `l2m04_0001` databases, repeat upgrade and verify only `m05_*`. Verify metadata
contains no names, addresses, emails, phones, document text, prompt/response body or secrets.

## 6. Security, architecture and honest evidence

Prove organization isolation for block indexes, candidates, entity heads, review bindings and
cursors. Seed body/PII/secret canaries and search SQL, content metadata, status, audit, metrics,
exceptions and logs. Assert domain is framework-free; M05 imports M04 only through public v1,
implements no M08 internals, calls no LLM in the decision path and writes no production Layer 3.

Evidence must record commit/tree, environment, M04/gold/policy checksums, exact commands/results,
metric counts, coverage, skips and live blockers. Local M05 evidence may advance CP-L2-03 only to
IN PROGRESS; M06/M07, production persistence/transport/content and relevant live acceptance remain.
