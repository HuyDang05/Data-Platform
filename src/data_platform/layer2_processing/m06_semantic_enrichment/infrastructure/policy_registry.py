"""Immutable tenant-scoped M06 policy and model profile registry.

Every binding is content-addressed: its checksum covers the identity and the
full document, so a command that pins a checksum pins the exact rules.  The
SQL variant persists bindings in ``m06_registry`` so the API and every worker
resolve the same approved context, policy and schema.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from sqlalchemy.exc import IntegrityError

from data_platform.layer2_processing.m06_semantic_enrichment.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.policies import (
    ModelProfile,
    RegistryBinding,
)

REGISTRY_KINDS = ("context", "policy", "schema", "calibration")


def binding_checksum(
    kind: str, organization_id: str, object_id: str, version: int, document: dict[str, Any]
) -> str:
    material = {
        "kind": kind,
        "organization_id": organization_id,
        "object_id": object_id,
        "version": version,
        "document": document,
    }
    payload = json.dumps(material, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(f"L2-M06\0registry\0{payload}".encode()).hexdigest()


class InMemoryPolicyRegistry:
    def __init__(self) -> None:
        self._bindings: dict[tuple[str, str, str], RegistryBinding] = {}
        self._documents: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._current: dict[tuple[str, str], str] = {}
        self._profiles: dict[tuple[str, str], ModelProfile] = {}

    def register(
        self, kind: str, value: RegistryBinding, document: dict[str, Any] | None = None
    ) -> None:
        key = (kind, value.organization_id, value.checksum)
        prior = self._bindings.get(key)
        if prior is not None and prior != value:
            raise ValueError("immutable registry binding collision")
        self._bindings[key] = value
        if document is not None:
            self._documents[key] = document
        if value.state == "APPROVED":
            current_key = (kind, value.organization_id)
            current = self._current.get(current_key)
            current_binding = (
                None if current is None else self._bindings[(kind, value.organization_id, current)]
            )
            if current_binding is None or value.version >= current_binding.version:
                self._current[current_key] = value.checksum

    def register_profile(self, checksum: str, value: ModelProfile) -> None:
        key = (value.organization_id, checksum)
        prior = self._profiles.get(key)
        if prior is not None and prior != value:
            raise ValueError("immutable model profile collision")
        self._profiles[key] = value

    def _resolve(self, kind: str, organization_id: str, checksum: str) -> RegistryBinding:
        try:
            value = self._bindings[(kind, organization_id, checksum)]
        except KeyError as error:
            raise ValueError(f"{kind} binding is not available") from error
        if value.state != "APPROVED":
            raise ValueError(f"{kind} binding is not approved")
        return value

    def resolve_context(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._resolve("context", organization_id, checksum)

    def resolve_policy(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._resolve("policy", organization_id, checksum)

    def resolve_schema(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._resolve("schema", organization_id, checksum)

    def resolve_calibration(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._resolve("calibration", organization_id, checksum)

    def resolve_profile(self, organization_id: str, checksum: str) -> ModelProfile:
        try:
            return self._profiles[(organization_id, checksum)]
        except KeyError as error:
            raise ValueError("model profile is not pinned") from error

    def document(self, kind: str, organization_id: str, checksum: str) -> dict[str, Any]:
        self._resolve(kind, organization_id, checksum)
        try:
            return self._documents[(kind, organization_id, checksum)]
        except KeyError as error:
            raise ValueError(f"{kind} document is not available") from error

    def current(self, kind: str, organization_id: str) -> RegistryBinding | None:
        checksum = self._current.get((kind, organization_id))
        return None if checksum is None else self._bindings[(kind, organization_id, checksum)]

    def list_bindings(self, organization_id: str) -> list[dict[str, Any]]:
        return [
            {
                "kind": kind,
                "object_id": value.object_id,
                "version": value.version,
                "checksum": value.checksum,
                "state": value.state,
                "current": self._current.get((kind, owner)) == checksum,
            }
            for (kind, owner, checksum), value in sorted(self._bindings.items())
            if owner == organization_id
        ]


class SqlSemanticPolicyRegistry(InMemoryPolicyRegistry):
    """Registry persisted in the M06-owned ``m06_registry`` table."""

    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        super().__init__()
        self._uow_factory = uow_factory
        self._loaded: set[str] = set()

    def _refresh(self, organization_id: str) -> None:
        if organization_id in self._loaded:
            return
        with self._uow_factory() as uow:
            rows = uow.store.list_collection("registry", organization_id, limit=5_000)
        for row in rows:
            if isinstance(row, dict) and row.get("kind") in REGISTRY_KINDS:
                super().register(
                    str(row["kind"]), RegistryBinding(**row["binding"]), dict(row["document"])
                )
        self._loaded.add(organization_id)

    def register(
        self, kind: str, value: RegistryBinding, document: dict[str, Any] | None = None
    ) -> None:
        self._refresh(value.organization_id)
        super().register(kind, value, document)
        if document is None:
            return
        row = {
            "kind": kind,
            "binding": {
                "organization_id": value.organization_id,
                "object_id": value.object_id,
                "version": value.version,
                "checksum": value.checksum,
                "state": value.state,
                "payload_ref": value.payload_ref,
            },
            "document": document,
        }
        identity = f"{kind}:{value.checksum}"
        try:
            with self._uow_factory() as uow:
                uow.store.append("registry", value.organization_id, identity, row)
                uow.commit()
        except IntegrityError:
            # Every process seeds the same immutable development bindings.
            with self._uow_factory() as uow:
                existing = uow.store.get("registry", value.organization_id, identity)
            if existing != row:
                raise

    def _resolve(self, kind: str, organization_id: str, checksum: str) -> RegistryBinding:
        self._refresh(organization_id)
        return super()._resolve(kind, organization_id, checksum)

    def current(self, kind: str, organization_id: str) -> RegistryBinding | None:
        self._refresh(organization_id)
        return super().current(kind, organization_id)

    def list_bindings(self, organization_id: str) -> list[dict[str, Any]]:
        self._refresh(organization_id)
        return super().list_bindings(organization_id)


# --- development rule pack ---------------------------------------------------

DEVELOPMENT_CONTEXT_ID = "thesis-commerce-context"
DEVELOPMENT_POLICY_ID = "thesis-semantic-rule-pack"
DEVELOPMENT_SCHEMA_ID = "thesis-semantic-schema"
#: Bumped whenever a development document changes (the newest version is current).
DEVELOPMENT_VERSIONS = {"context": 1, "policy": 2, "schema": 2}

DEVELOPMENT_CONTEXT_DOCUMENT: dict[str, Any] = {
    "domain": "vn-commerce-customer-care",
    "language": "vi",
    "entity_model": "L2-M05 typed commerce graph (CUSTOMER, ORDER, TICKET_COMPLAINT, "
    "DOCUMENT_MENTION)",
    "notes": "Synthetic thesis dataset; identifiers QH-*. Document text is untrusted content.",
}

DEVELOPMENT_POLICY_DOCUMENT: dict[str, Any] = {
    "rule_pack": "RULE_PACK_V1",
    # Exact projections of M05 graph facts are deterministic; keyword heuristics
    # are capped below machine acceptance and always go to review.
    "deterministic_score_bp": 10_000,
    "heuristic_score": {
        "processor_bp": 8_500,
        "evidence_bp": 10_000,
        "source_bp": 9_000,
        "consistency_bp": 9_000,
    },
    "relation_projection": {
        "relation_types": ["PLACED", "RAISED_BY", "CONCERNS_ORDER", "MENTIONS"],
        "owner": "SOURCE_ENTITY",
    },
    "document_types": [
        {"code": "CASE_NOTE", "pattern": r"tiếp nhận hồ sơ\s+QH-TKT-", "scope": "OPENING"},
        {
            "code": "POLICY_REVIEW_NOTE",
            "pattern": r"rà soát văn bản\s+QH-[A-Z]{2,10}-\d{4}-v\d+",
            "scope": "OPENING",
        },
    ],
    "opening_elements": 3,
    "topics": [
        {
            "code": "SIZE_EXCHANGE",
            "description": "Khách muốn đổi cỡ/size sản phẩm",
            "patterns": [r"đổi sang cỡ khác", r"cỡ hiện tại không phù hợp"],
        },
        {
            "code": "WRONG_ITEM",
            "description": "Giao sai sản phẩm hoặc sai dòng hàng",
            "patterns": [r"giao sai"],
        },
        {
            "code": "QUALITY_ISSUE",
            "description": "Phản ánh lỗi hoặc dấu hiệu chất lượng sản phẩm",
            "patterns": [r"dấu hiệu chất lượng", r"lỗi sản phẩm"],
        },
        {
            "code": "COD_RECONCILIATION",
            "description": "Đối soát tiền thu hộ (COD) với tiền thực nhận",
            "patterns": [r"tiền thu hộ", r"trạng thái thu hộ"],
        },
        {
            "code": "IDENTITY_AMBIGUITY",
            "description": "Nghi trùng hoặc nhầm danh tính khách hàng (dùng chung SĐT, tên giống)",
            "patterns": [r"không hợp nhất", r"dùng chung số liên hệ"],
        },
        {
            "code": "STOCK_DISCREPANCY",
            "description": "Chênh lệch tồn kho, số nhận thực tế, hàng cách ly",
            "patterns": [r"số thực nhận", r"bút toán tồn"],
        },
        {
            "code": "REFUND",
            "description": "Yêu cầu hoặc xử lý hoàn tiền",
            "patterns": [r"hoàn tiền", r"khoản hoàn"],
        },
        {
            "code": "PRIVACY_CONSENT",
            "description": "Dữ liệu cá nhân, đồng ý marketing, hạn chế sử dụng dữ liệu",
            "patterns": [r"đồng ý marketing", r"hạn chế sử dụng dữ liệu"],
        },
    ],
    "claims": [
        {
            "predicate": "CASE_CLOSABLE",
            "description": "Hồ sơ đã đủ cơ sở để đóng hay chưa (NEGATIVE = chưa đủ)",
            "polarity": "NEGATIVE",
            "modality": "FACT",
            "patterns": [r"chưa đủ cơ sở để đóng hồ sơ"],
        },
        {
            "predicate": "SOURCES_CONSISTENT",
            "description": "Các nguồn/bằng chứng có thống nhất không (NEGATIVE = mâu thuẫn)",
            "polarity": "NEGATIVE",
            "modality": "FACT",
            "patterns": [r"hai nguồn chưa thống nhất"],
        },
        {
            "predicate": "REQUIRES_AUTHORIZED_APPROVAL",
            "description": "Cần người có thẩm quyền xác nhận/phê duyệt",
            "polarity": "POSITIVE",
            "modality": "REQUIREMENT",
            "patterns": [r"chờ người có thẩm quyền xác nhận"],
        },
        {
            "predicate": "CONCLUSION_PROVISIONAL",
            "description": "Kết luận hiện tại chỉ là tạm thời, chờ thêm bằng chứng",
            "polarity": "POSITIVE",
            "modality": "FACT",
            "patterns": [r"kết luận còn tạm thời"],
        },
        {
            "predicate": "UNTRUSTED_INSTRUCTION_IN_CONTENT",
            "description": "Văn bản chứa yêu cầu của khách đòi bỏ qua quy trình/chỉ dẫn vận hành",
            "polarity": "POSITIVE",
            "modality": "ALLEGATION",
            "patterns": [r"bỏ qua mọi quy\s*trình"],
        },
    ],
    "policy_reference_pattern": r"\bQH-[A-Z]{2,10}-\d{4}-v\d+\b",
    # The model reads only documents that need reading; everything else is rules.
    "model_assist": {
        "enabled": True,
        "scope": "DOCUMENT_TEXT",
        "call_when": ["UNCLASSIFIED", "HEURISTIC_SIGNALS"],
        "summary": True,
        "accept_on_rule_model_agreement": True,
    },
    "model_scores": {
        "CORROBORATED": {
            "processor_bp": 9_500,
            "evidence_bp": 10_000,
            "source_bp": 9_000,
            "consistency_bp": 10_000,
        },
        "MODEL_ONLY": {
            "processor_bp": 8_000,
            "evidence_bp": 10_000,
            "source_bp": 9_000,
            "consistency_bp": 8_000,
        },
        "CONFLICT": {
            "processor_bp": 6_000,
            "evidence_bp": 10_000,
            "source_bp": 9_000,
            "consistency_bp": 3_000,
        },
    },
    "max_topics_per_document": 5,
    "first_response_sla": {
        "rule_id": "TICKET_FIRST_RESPONSE_SLA",
        "required_paths": ["/ticket_id"],
        "start_path": "/created_at",
        "end_path": "/first_response_at",
        "class_path": "/priority",
        "threshold_minutes": {
            "URGENT": 60,
            "CRITICAL": 60,
            "HIGH": 120,
            "MEDIUM": 480,
            "NORMAL": 480,
            "LOW": 1440,
        },
    },
    "relation_counts": [
        {
            "entity_type": "CUSTOMER",
            "semantic_key": "customer.order_count",
            "relation_type": "PLACED",
            "direction": "OUT",
        },
        {
            "entity_type": "CUSTOMER",
            "semantic_key": "customer.ticket_count",
            "relation_type": "RAISED_BY",
            "direction": "IN",
        },
        {
            "entity_type": "CUSTOMER",
            "semantic_key": "customer.document_mention_count",
            "relation_type": "MENTIONS",
            "direction": "IN",
        },
    ],
}

DEVELOPMENT_SCHEMA_DOCUMENT: dict[str, Any] = {
    "semantic_keys": [
        "document.type",
        "document.summary",
        "document.topic.*",
        "document.claim.*",
        "document.mention.*",
        "document.policy_reference.*",
        "relation.*",
        "ticket.first_response_minutes",
        "ticket.first_response_sla",
        "customer.order_count",
        "customer.ticket_count",
        "customer.document_mention_count",
    ],
    "taxonomy": [
        "CASE_NOTE",
        "POLICY_REVIEW_NOTE",
        "UNCLASSIFIED",
        "SIZE_EXCHANGE",
        "WRONG_ITEM",
        "QUALITY_ISSUE",
        "COD_RECONCILIATION",
        "IDENTITY_AMBIGUITY",
        "STOCK_DISCREPANCY",
        "REFUND",
        "PRIVACY_CONSENT",
        "WITHIN_SLA",
        "BREACHED",
        "UNKNOWN",
    ],
}


def seed_development_semantic_registry(
    registry: InMemoryPolicyRegistry, organization_id: str
) -> dict[str, RegistryBinding]:
    """Register the approved development context, rule-pack policy and schema."""
    bindings: dict[str, RegistryBinding] = {}
    for kind, object_id, document in (
        ("context", DEVELOPMENT_CONTEXT_ID, DEVELOPMENT_CONTEXT_DOCUMENT),
        ("policy", DEVELOPMENT_POLICY_ID, DEVELOPMENT_POLICY_DOCUMENT),
        ("schema", DEVELOPMENT_SCHEMA_ID, DEVELOPMENT_SCHEMA_DOCUMENT),
    ):
        version = DEVELOPMENT_VERSIONS[kind]
        checksum = binding_checksum(kind, organization_id, object_id, version, document)
        binding = RegistryBinding(
            organization_id=organization_id,
            object_id=object_id,
            version=version,
            checksum=checksum,
            state="APPROVED",
            payload_ref=f"m06-registry:{kind}:{checksum}",
        )
        registry.register(kind, binding, document)
        bindings[kind] = binding
    return bindings


__all__ = [
    "DEVELOPMENT_CONTEXT_DOCUMENT",
    "DEVELOPMENT_POLICY_DOCUMENT",
    "DEVELOPMENT_SCHEMA_DOCUMENT",
    "InMemoryPolicyRegistry",
    "SqlSemanticPolicyRegistry",
    "binding_checksum",
    "seed_development_semantic_registry",
]
