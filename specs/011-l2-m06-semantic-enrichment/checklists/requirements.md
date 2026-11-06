# Specification Quality Checklist: L2-M06 — Semantic Enrichment & Relation Extraction

**Purpose**: Kiểm tra canonical specification trước PLAN  
**Created**: 2026-11-05  
**Feature**: [spec.md](../spec.md)

## Boundary and ownership

- [x] CHK001 Owner, dependencies và forbidden responsibilities rõ
- [x] CHK002 Cross-module communication chỉ qua versioned public contracts
- [x] CHK003 Data/write/retention authority rõ

## Contract and security

- [x] CHK004 Contract version/maturity/compatibility rõ
- [x] CHK005 Tenant, secret, ACL, masking, audit và safe errors kiểm thử được
- [x] CHK006 Retry, budget, idempotency, fencing, checkpoint và recovery bị giới hạn

## Requirement completeness

- [x] CHK007 `L2-M06-BR01..BR14` và `L2-M06-AC01..AC10` được map
- [x] CHK008 `T06-01..T06-14` có proposed coverage, không gọi là test đã chạy
- [x] CHK009 `L2-NFR-01..24` được phân loại với owner/gate/lý do
- [x] CHK010 Scenarios, edge cases, states và forbidden transitions rõ
- [x] CHK011 Success criteria có phép đo/điều kiện, không điền kết quả giả
- [x] CHK012 Không còn `[NEEDS CLARIFICATION]`; thiếu config fail closed

## Specification quality

- [x] CHK013 Mandatory headings của active module template được giữ đúng thứ tự
- [x] CHK014 Spec tập trung observable behavior; technical constraints tách riêng
- [x] CHK015 MVP/exclusions không mở connector/OCR/search/business action
- [x] CHK016 M06 accepted, intermediate committed và final published được phân biệt
- [x] CHK017 Ba execution modes dùng cùng ownership/contract semantics
- [x] CHK018 Dependency delta không trao quyền ghi state owner khác cho M06

## Verification and evidence readiness

- [x] CHK019 Evidence cần có cho unit/contract/architecture/security/recovery/experiment đã xác định
- [x] CHK020 Fake/local/production-like/real-model evidence được phân biệt
- [ ] CHK021 Implementation tests và `T06-01..T06-14` đã pass
- [ ] CHK022 Required contract deltas đã implemented/verified
- [ ] CHK023 Real-model/calibration và M08 E2E đã accepted
- [ ] CHK024 Checkpoint hoặc production readiness đã được promotion

## Notes

- CHK001–CHK020 đánh giá **specification**, không chứng nhận runtime.
- CHK021–CHK024 chưa check vì M06 là skeleton và dependencies mới `DRAFT/PROPOSED`.
- Validation iteration 1: không còn omission BR/AC/T06/NFR hoặc clarification blocker.

