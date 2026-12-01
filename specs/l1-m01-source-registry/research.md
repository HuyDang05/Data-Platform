<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Chỉ hai loại nguồn chạy được (MongoDB, Google Drive); các loại còn lại dừng ở catalog.
> - Phát hành cấu hình được thực hiện cùng transaction phát hành manifest của L1-M03, không phải thao tác riêng của người dùng trên console.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Phase 0 Research — L1-M01 Source Registry

**Date**: 2026-10-11  
**Status**: Complete for planning; contract candidates remain DRAFT.

## R01 — Runtime and structure

**Decision**: Reuse the pinned synchronous Python/FastAPI/Pydantic/SQLAlchemy/PostgreSQL stack and create `layer1/source_registry` with its own domain, application, infrastructure and API.

**Rationale**: The foundation proves these versions; module-shaped layout exposes ownership and prevents M01/M02/M03 mixing.

**Alternatives considered**: generic `layer1/domain` folders (ambiguous ownership); microservice/async rewrite (violates baseline, no business gain).

## R02 — UUIDv7

**Decision**: Pin `uuid6==2025.0.1` behind an injectable `Uuid7Generator`; tests use a deterministic fake.

**Rationale**: Current Python/PostgreSQL baseline lacks the required generator; a tested RFC 9562 implementation avoids UUIDv4 fallback.

**Alternatives considered**: custom bit implementation (correctness risk); DB extension (environment coupling); UUIDv4 (spec violation).

## R03 — Config representation and immutability

**Decision**: Framework-free closed endpoint/scope unions in domain/contracts; canonical JSONB in persistence. Config content is immutable immediately; each technical edit creates a DRAFT.

**Rationale**: Preserves history and six-type typing without provider tables or a nullable mega-table. DB enforces coarse constraints; contract/domain tests enforce discriminated detail.

**Alternatives considered**: table per source type; wide nullable table; in-place DRAFT edits.

## R04 — Transaction, locking and ETag

**Decision**: READ COMMITTED transactions with source-row `SELECT FOR UPDATE`, deterministic related locks and unique/partial race guards. Strong quoted ETag derives from source ID + `row_version`.

**Rationale**: Matches repository conventions and serializes version allocation/publish without global SERIALIZABLE isolation.

**Alternatives considered**: process locks; serializable everywhere; config-hash ETag that misses owner/lifecycle changes.

## R05 — Idempotency

**Decision**: Receipt key is `(organization_id, command_kind, idempotency_key)`. Canonical hash includes target, normalized payload and relevant precondition, but excludes trace IDs/raw secrets. Receipt, mutation, audit and outbox commit together; retention is 24 hours.

**Rationale**: Equal replay is exact, changed business intent conflicts, and crashes cannot leave mutation without replay evidence.

**Alternatives considered**: actor-scoped key (duplicate effect); durable IN_PROGRESS workflow (unneeded); raw body storage (secret risk).

## R06 — Disable/revoke

**Decision**: Disable returns HTTP 202 after committing DISABLED, audit, receipt and `ReferenceRevokeRequestedV1`; response says PENDING. M03 later supplies correlated outcome; CP01 proves it with fakes.

**Rationale**: Preserves ownership and prevents false REVOKED claims without a distributed transaction.

**Alternatives considered**: cross-DB write; call M03 while locked; immediate 200/REVOKED.

## R07 — Archive confirmation

**Decision**: M01 issues a short-lived plaintext token once, persists only its digest, and atomically consumes the row with archive.

**Rationale**: Guarantees one-time semantics and avoids distributed token-consumption races.

**Alternatives considered**: stateless token (replayable); external non-atomic validator.

## R08 — Observed health

**Decision**: Use an event-fed, non-authoritative `source_health_projections` read model with upstream revision/observed time.

**Rationale**: Stable list filtering/pagination cannot be composed reliably with per-page external calls; projection never drives lifecycle.

**Alternatives considered**: health on aggregate (wrong ownership); synchronous M03 list join; remove filter (BR10 violation).

## R09 — Access and audit

**Decision**: Map shared transport tenant/actor at ingress to M01 organization/principal and immutable roles. M01 owns a BR12-complete append-only audit ledger.

**Rationale**: Prevents domain vocabulary drift. Foundation audit lacks request ID, hashes and reason and cannot be M01's normative ledger.

**Alternatives considered**: cross-foundation rename in this feature; write foundation audit as source of truth.

## R10 — Contracts and errors

**Decision**: `/api/v1`, exact `schema_version: 1.0`, strict schemas and `application/problem+json` with typed L1-C09 extensions. Unknown majors fail; payload changes need explicit version review.

**Rationale**: Existing shared ErrorEnvelope cannot carry hyphenated L1 codes, violations, ETag and failed gates compatibly.

**Alternatives considered**: silently extend shared envelope; free-form error details.

## R11 — Migration ownership

**Decision**: Keep physical schema `layer1_integration` and the reserved Layer 1 Alembic environment, but assign M01 tables, `l1m01_####` revisions and `l1_m01` branch label exclusively to M01.

**Rationale**: Reconciles designed deployment with constitution ownership without inventing extra infrastructure.

**Alternatives considered**: separate PostgreSQL schema/Alembic environment per module; unprefixed shared revisions.

## R12 — Candidate versions and reactivation

**Decision**: Allow multiple DRAFT/VALIDATED candidates and publish any exact eligible one. DISABLED may reactivate using the existing PUBLISHED config after fresh gates.

**Rationale**: Spec imposes no single-candidate rule; disable does not alter config lifecycle.

**Alternatives considered**: latest-only publication; fake new version solely for reactivation.

## Gate decisions carried to Wave S2

Before implementation, reviewers must reconcile Connector Read Reference ownership; register L1-C01/L1-C02/L1-C09 and publish-fact contracts; name owner/credential dependency owners; and approve Disable 202/PENDING semantics. These are contract-convergence gates, not unresolved Technical Context placeholders.
