<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Tự liên kết theo điểm bị tắt (chỉ tầng tất định tự liên kết).
> - Cổng thủ công theo cohort ≥ 2 nguồn và một worker là ràng buộc thực tế phát sinh.
> - Thêm quan hệ đề cập/đồng tham chiếu và khai báo ngoài phạm vi (`l2w5_0001`).
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research — L2-M05 Entity Resolution & Record Linkage

## R01 — Upstream artifact resolution

**Decision**: Add an M04-owned public resolver that maps M01's generic immutable artifact to an
exact terminal `NormalizationBatchReferenceV1`; M05 then reads only through M04 public v1.

**Rationale**: The existing reader requires batch/root identity unavailable from the generic M01
artifact. Owner resolution closes the gap without private repository access.

**Alternatives considered**: direct M04 DB lookup; duplicate M04 DTO; changing M01 to carry every
owner-specific field. All were rejected for ownership or coupling.

## R02 — Ordered multi-pass blocking

**Decision**: Candidate generation is the deduplicated union of versioned blocks: trusted exact
identifier; normalized email/phone; order/ticket number; typed foreign reference; composite
name/address; and document-mention identifier/name blocks. Organization/type/source/temporal gates
run first. Limits are 200 candidates/member, 100/similarity block and 20,000/unit; canonical
truncation emits `CANDIDATE_LIMIT_REACHED` and removes auto-link eligibility when coverage is unsafe.

**Rationale**: Multiple explainable blocks retain recall while avoiding all-pairs work.

**Alternatives considered**: one block, unbounded pairs, phonetic-only or vector-nearest-neighbor
canonical gate. These either miss matches, are unsafe, language-sensitive or hard to reproduce.

## R03 — Typed features and deterministic score

**Decision**: Use a closed feature registry. Each feature records version, availability, integer
basis-point value `0..10000` or categorical outcome, evidence, fixed weight and signed contribution.
Score uses a fixed denominator and registered half-even rounding; missing/non-comparable values
contribute zero without implicit renormalization. Persist pre-conflict score and policy checksum.

**Rationale**: Fixed-point arithmetic and explicit missingness give portable byte-identical replay.

**Alternatives considered**: floats, opaque classifiers, mutable embeddings and per-candidate weight
renormalization. Rejected for drift or sparse-evidence inflation.

## R04 — Conflict and decision precedence

**Decision**: Evaluate binding/type validity → fatal conflicts → reviewable conflicts → exact-version
review outcome → minimum evidence → score zone. Fatal conflict gives `NO_LINK`; reviewable conflict
caps at `NEEDS_REVIEW`. Review cannot override tenant/type/fatal conflict. Name-only, address-only
and LLM-only evidence never satisfies auto-link.

**Rationale**: Authoritative opposing evidence must not become a mere score penalty.

**Alternatives considered**: score-first penalties, reviewer override of structural conflicts, one
minimum-evidence rule for all types.

## R05 — Threshold calibration and promotion

**Decision**: Store thresholds as basis points per entity/candidate/source segment. `9000/7000` are
inactive seeds. Split gold by entity cluster, stratify, tune on calibration data in 50-point steps,
freeze policy, then evaluate once on held-out data. Initial promotion gates per segment: zero fatal-
conflict links; precision ≥99.5%; registered 95% precision lower bound ≥99.0%; cluster false-merge
incidence ≤0.5%; candidate recall ≥95%; auto-link+review recall ≥99%; false-split ≤5%; at least 200
held-out positive and 1,000 labeled non-match candidate pairs. Insufficient segments remain review.

**Rationale**: Cluster splitting prevents leakage; segment gates keep strong sources from hiding
unsafe ones and prioritize avoiding costly false merges.

**Alternatives considered**: global threshold, acceptance-set tuning, F1-only, tiny zero-FP sample.

## R06 — Gold evaluation semantics

**Decision**: Gold contains clusters plus explicit labeled pair universe. Measure candidate recall
before scoring. Report TP/FP/TN/FN, precision/recall/F1, pairwise false-merge/false-split, cluster
false-merge/false-split incidence, and auto-link+review recall. Persist exact numerators,
denominators, zero-denominator/sampling rules, segment and fixture/policy checksums.

**Rationale**: Candidate-only metrics hide blocking misses; accuracy hides errors among many
nonmatches; rounded percentages cannot be audited.

**Alternatives considered**: accuracy-only, generated-candidate-only metrics, dashboard/prose-only.

## R07 — Stable entity and snapshot identity

**Decision**: Allocate opaque organization-bound `entity_id` once through an idempotent creation
receipt. Every semantic change creates immutable monotonic snapshots; no-op recomputation reuses the
head. Snapshot checksum includes entity/version, ordered membership, canonical attributes,
validity, policy and predecessor.

**Rationale**: Membership-derived identity churns on correction; mutable golden records erase history.

**Alternatives considered**: content-derived entity ID, new ID for every snapshot, mutable record.

## R08 — Membership, mention and survivorship

**Decision**: Membership binds exact M04 member version and is bitemporal. One version belongs to at
most one compatible active SAME_AS cluster. DocumentMention remains independently addressable and
links through relations. Field survivorship uses eligible state → source trust → effective
validity/recency → canonical member ID. Selected and opposing evidence remain attributed; no
arrival-time tie-break, blending or invention.

**Rationale**: Exact versioning prevents drift; mention separation preserves citations; deterministic
survivorship prevents replay flip-flop.

**Alternatives considered**: latest arrival, trust-only winner, destructive winner-only storage.

## R09 — Explicit merge/split continuation

**Decision**: Established-cluster merge and all splits require review in MVP. A deterministic anchor
(trusted anchor member → earliest semantic creation receipt → canonical member ID) retains the
entity ID; other merged IDs are superseded and split components receive idempotent new IDs. Validate
complete affected clusters for conflicts and membership conservation before apply.

**Rationale**: One continuation prevents identity ambiguity and transitive false merge.

**Alternatives considered**: both IDs active, worker-selected survivor, pair auto-link merging
established clusters.

## R10 — Incremental manifest, checkpoints and atomicity

**Decision**: Freeze input/policy/review/member/impact roots before work. Checkpoints cover work
manifest, candidate, decision, transition and terminal positions. Apply the bounded impact set
atomically with decisions, snapshots, memberships, relations, supersession, impact summary, outbox
and checkpoint. Lock/CAS affected heads in canonical ID order; stale heads force recomputation.
Overflow beyond 100 heads, 1,000 members or 10,000 edges quarantines without mutation.

**Rationale**: Frozen manifests resume exactly; cluster mutation cannot expose a partial cascade.

**Alternatives considered**: live candidate enumeration during resume, pairwise partial commit,
blind retry on stale cluster head.

## R11 — M08 review contract gap

**Decision**: M05 publishes `EntityReviewRequirementV1`. Runtime application of outcomes remains
disabled until M08 owns a versioned reviewed-decision contract. A design-time compatibility oracle
and fake port may test exact candidate binding but do not publish M08 behavior.

**Rationale**: M05 cannot assign itself M08 ownership or claim CP-L2-04 evidence.

**Alternatives considered**: M05-owned review outcome or untyped/manual review input.

## R12 — Storage, privacy and optional LLM

**Decision**: SQL stores tenant-first identities, versions, digests, scores, safe reason codes and
transitions only. Sensitive bodies use sealed checksum-addressed content; block keys use
organization-scoped keyed digests and key version. MVP has no LLM adapter. A future assist port may
propose bounded candidates/advisory prose, but deterministic gates ignore LLM-only evidence and
operational surfaces record only safe provider/template version plus response checksum.

**Rationale**: Limits PII exposure and makes optional-assist failure irrelevant to decisions.

**Alternatives considered**: SQL PII bodies, global unsalted hashes, LLM score/gate or audit prose.
