"""Rule-based reading of Vietnamese questions: one intent, at most one identity."""

from __future__ import annotations

import pytest

from data_platform.layer4_access.wiring.understanding import fold, identity_of, read_question

ENT = "ent_d96ceaaa6b33fb070ad743990dde1640"


@pytest.mark.parametrize(
    ("text", "kind", "value", "types"),
    [
        (f"Thông tin về {ENT}", "ENTITY_ID", ENT, ()),
        ("Khách QH-CUST-001139 là ai?", "CODE", "QH-CUST-001139", ("CUSTOMER",)),
        ("đơn qh-ord-0006657 giao chưa", "CODE", "QH-ORD-0006657", ("ORDER",)),
        ("Ticket QH-TKT-0000775 xử lý tới đâu", "CODE", "QH-TKT-0000775", ("TICKET_COMPLAINT",)),
        ("email kh001139@quanghuy.test", "EMAIL", "kh001139@quanghuy.test", ("CUSTOMER",)),
        ("số +84 90 001 1138 của ai", "PHONE", "+84 90 001 1138", ("CUSTOMER",)),
        ("Khách hàng Thành Đặng có mấy đơn?", "NAME", "Thành Đặng", ("CUSTOMER",)),
        ("chị Trần Thị Anna đã đặt gì", "NAME", "Trần Thị Anna", ("CUSTOMER",)),
        ('Tìm "Khách hàng giả lập 3018"', "NAME", "Khách hàng giả lập 3018", ("CUSTOMER",)),
    ],
)
def test_identity_kinds(text: str, kind: str, value: str, types: tuple[str, ...]) -> None:
    identity = identity_of(text)
    assert identity is not None
    assert (identity.kind, identity.value, identity.entity_types) == (kind, value, types)


def test_no_identity_in_a_policy_question() -> None:
    assert identity_of("chính sách đổi trả hàng như thế nào?") is None
    assert identity_of("khách hàng muốn trả hàng vì giao chậm") is None  # no capitalized name


@pytest.mark.parametrize(
    ("text", "mode", "intent"),
    [
        ("Khách hàng Thành Đặng có thông tin gì", "AUTO", "ENTITY"),
        ("Các đơn hàng của khách hàng Thành Đặng", "AUTO", "RELATIONSHIP"),
        ("khach hang QH-CUST-001139 da dat nhung don nao", "AUTO", "RELATIONSHIP"),
        ("Nguồn gốc dữ liệu của QH-CUST-001139", "AUTO", "PROVENANCE"),
        ("chính sách đổi trả", "AUTO", "TEXT"),
        ("Khách hàng Thành Đặng", "GRAPH", "RELATIONSHIP"),
        ("Khách hàng Thành Đặng", "LINEAGE", "PROVENANCE"),
        ("Khách hàng Thành Đặng hoàn tiền", "LEXICAL", "TEXT"),  # explicit text mode wins
    ],
)
def test_intent(text: str, mode: str, intent: str) -> None:
    assert read_question(text, mode).intent == intent


def test_fold_removes_vietnamese_accents() -> None:
    assert fold("  ĐƠN   Hàng của Đặng ") == "don hang cua dang"
