"""Versioned, checksummed M07 policy bundle (chunking + SEMANTIC_TEXT + LEXICAL).

The bundle is code-reviewed configuration: one approved version per
organization, identified by the SHA-256 of its canonical JSON.  Every step
pins that checksum in its input root, so a changed dictionary or label table
always produces a new chunk set and a new lexical profile - never a silent
drift of existing vectors.
"""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

POLICY_ID = "thesis-m07-semantic-text"
POLICY_VERSION = 1

_DOCUMENT: dict[str, Any] = {
    "policy_id": POLICY_ID,
    "version": POLICY_VERSION,
    "input_mode": "SEMANTIC_TEXT",
    "asset_scope": "DOCUMENTS_ONLY",
    "chunk": {
        "min_tokens": 200,
        "target_tokens": 500,
        "hard_max_tokens": 700,
        "overlap_tokens": 48,
        "max_repack_passes": 2,
        # The context header is part of the token budget, never more than this.
        "max_header_tokens": 160,
    },
    "tokenizer": {"id": "m07-unicode-word-v1"},
    "render": {"id": "m07-render-semantic-v1", "line_separator": "\n"},
    "masking": {
        "id": "m07-mask-v1",
        "token": "[ẨN]",
        "patterns": [
            {"code": "EMAIL", "pattern": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"},
            {"code": "PHONE", "pattern": r"(?<![\w-])(?:\+84|0)\d(?:[ .]?\d){8,9}(?![\w-])"},
        ],
    },
    "semantic_text": {
        # Only accepted M06 results become context; review-required never does.
        "accepted_bases": ["MACHINE", "HUMAN_REVIEWED"],
        "title": "Ngữ cảnh đã kiểm chứng",
        "document_types": {
            "CASE_NOTE": "Ghi chú hồ sơ xử lý",
            "POLICY_REVIEW_NOTE": "Ghi chú rà soát chính sách",
        },
        "topics": {
            "SIZE_EXCHANGE": "Đổi cỡ sản phẩm",
            "WRONG_ITEM": "Giao sai sản phẩm",
            "QUALITY_ISSUE": "Lỗi chất lượng sản phẩm",
            "COD_RECONCILIATION": "Đối soát tiền thu hộ (COD)",
            "IDENTITY_AMBIGUITY": "Nghi trùng / nhầm danh tính khách",
            "STOCK_DISCREPANCY": "Chênh lệch tồn kho",
            "REFUND": "Hoàn tiền",
            "PRIVACY_CONSENT": "Dữ liệu cá nhân / đồng ý sử dụng",
        },
        "claims": {
            "CASE_CLOSABLE:POSITIVE": "Hồ sơ đủ cơ sở để đóng",
            "CASE_CLOSABLE:NEGATIVE": "Hồ sơ chưa đủ cơ sở để đóng",
            "SOURCES_CONSISTENT:POSITIVE": "Các nguồn thống nhất",
            "SOURCES_CONSISTENT:NEGATIVE": "Hai nguồn chưa thống nhất",
            "REQUIRES_AUTHORIZED_APPROVAL:POSITIVE": "Cần người có thẩm quyền xác nhận",
            "REQUIRES_AUTHORIZED_APPROVAL:NEGATIVE": "Không cần phê duyệt thêm",
            "CONCLUSION_PROVISIONAL:POSITIVE": "Kết luận còn tạm thời",
            "CONCLUSION_PROVISIONAL:NEGATIVE": "Kết luận đã chắc chắn",
            "UNTRUSTED_INSTRUCTION_IN_CONTENT:POSITIVE": "Văn bản chứa yêu cầu không tin cậy",
            "UNTRUSTED_INSTRUCTION_IN_CONTENT:NEGATIVE": "Không có yêu cầu bất thường",
        },
        "mention_types": {
            "CUSTOMER_REFERENCE": "khách hàng",
            "ORDER_REFERENCE": "đơn hàng",
            "TICKET_COMPLAINT_REFERENCE": "ticket",
            "DOCUMENT_MENTION_REFERENCE": "tài liệu",
            "UNRESOLVED_IDENTIFIER": "mã chưa liên kết",
        },
    },
    "lexical": {
        "analyzer_version": "m07-lexical-analyzer-v1",
        "k1": 1.2,
        "b": 0.75,
        "bigrams": True,
        "aliases": [
            {"pattern": r"(?P<prefix>qh-(?:ord|tkt))-\d{4}-(?P<number>\d+)", "width": 7},
        ],
        "synonyms": [
            {
                "concept": "size_exchange",
                "phrases": [
                    "đổi size",
                    "đổi cỡ",
                    "đổi kích cỡ",
                    "đổi sang cỡ khác",
                    "đổi kích thước",
                ],
            },
            {
                "concept": "cod",
                "phrases": ["cod", "thu hộ", "tiền thu hộ", "thanh toán khi nhận hàng"],
            },
            {
                "concept": "refund",
                "phrases": ["hoàn tiền", "khoản hoàn", "refund", "trả lại tiền", "hoàn trả tiền"],
            },
            {
                "concept": "wrong_item",
                "phrases": ["giao sai", "giao nhầm", "sai sản phẩm", "nhầm hàng", "sai hàng"],
            },
            {
                "concept": "quality_issue",
                "phrases": [
                    "lỗi chất lượng",
                    "hàng lỗi",
                    "lỗi sản phẩm",
                    "hư hỏng",
                    "dấu hiệu chất lượng",
                ],
            },
            {
                "concept": "stock_discrepancy",
                "phrases": [
                    "chênh lệch tồn kho",
                    "lệch kho",
                    "lệch tồn",
                    "số thực nhận",
                    "bút toán tồn",
                ],
            },
            {
                "concept": "identity_ambiguity",
                "phrases": [
                    "trùng khách",
                    "nhầm danh tính",
                    "dùng chung số",
                    "không hợp nhất",
                    "trùng danh tính",
                ],
            },
            {
                "concept": "privacy_consent",
                "phrases": [
                    "dữ liệu cá nhân",
                    "đồng ý marketing",
                    "hạn chế sử dụng dữ liệu",
                    "quyền riêng tư",
                ],
            },
            {"concept": "customer", "phrases": ["khách hàng", "customer", "người mua"]},
            {"concept": "order", "phrases": ["đơn hàng", "order", "mã đơn"]},
            {
                "concept": "ticket",
                "phrases": ["ticket", "phiếu hỗ trợ", "yêu cầu hỗ trợ", "khiếu nại"],
            },
            {
                "concept": "approval",
                "phrases": ["phê duyệt", "người có thẩm quyền", "duyệt", "approve"],
            },
            {
                "concept": "shipping",
                "phrases": [
                    "giao hàng",
                    "vận chuyển",
                    "đơn vị vận chuyển",
                    "shipper",
                    "đối tác vận chuyển",
                ],
            },
        ],
    },
}


def _canonical(document: dict[str, Any]) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


@dataclass(frozen=True, slots=True)
class PolicyBinding:
    object_id: str
    version: int
    checksum: str
    state: str = "APPROVED"


class StaticM07PolicyCatalog:
    """The approved bundle per organization, plus exact lookup by checksum."""

    def __init__(self, document: dict[str, Any] | None = None) -> None:
        self._document = deepcopy(document or _DOCUMENT)
        self._checksum = sha256(_canonical(self._document)).hexdigest()

    def current(self, organization_id: str) -> PolicyBinding:
        if not organization_id:
            raise ValueError("organization is required")
        return PolicyBinding(
            str(self._document["policy_id"]), int(self._document["version"]), self._checksum
        )

    def document(self, organization_id: str, checksum: str) -> dict[str, Any]:
        if not organization_id or checksum != self._checksum:
            raise ValueError("L2-M07-POLICY-NOT-APPROVED")
        return deepcopy(self._document)


def default_policy_document() -> dict[str, Any]:
    return deepcopy(_DOCUMENT)


__all__ = [
    "POLICY_ID",
    "POLICY_VERSION",
    "PolicyBinding",
    "StaticM07PolicyCatalog",
    "default_policy_document",
]
