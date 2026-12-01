"""POST masking of contact details nested anywhere in a composed response."""

from __future__ import annotations

from data_platform.layer4_access.m08_access_policy.application.enforce_post import enforce_post
from data_platform.layer4_access.wiring.policy import _mask_actions


def _response() -> dict[str, object]:
    return {
        "results": [
            {"payload": {"statement": "customer.order_count = 2"}},
            {
                "payload": {
                    "record": {
                        "fields": {
                            "/email": {"value": {"kind": "EMAIL", "value": "kh1@example.test"}},
                            "/phone": {"value": {"kind": "PHONE", "value": "+8490001138"}},
                        }
                    },
                    "value": {"kind": "EMAIL", "value": "kh1@example.test"},
                }
            },
            {
                "payload": {
                    "predicate": "/buyer",
                    "statement": "/buyer = {'phone': '+8490002656'}",
                    "value": {
                        "kind": "OBJECT",
                        "entries": {"phone": {"kind": "PHONE", "value": "+8490002656"}},
                    },
                }
            },
        ]
    }


def test_nested_email_and_phone_values_get_multi_token_pointers() -> None:
    actions = _mask_actions(_response(), {"mask-email", "mask-phone"})
    pointers = sorted(action.pointer for action in actions)
    assert pointers == [
        "/results/1/payload/record/fields/~1email/value/value",
        "/results/1/payload/record/fields/~1phone/value/value",
        "/results/1/payload/value/value",
        "/results/2/payload/statement",
        "/results/2/payload/value/entries/phone/value",
    ]


def test_statement_beside_a_masked_value_is_masked() -> None:
    payload = {
        "masked_fields": [],
        "results": [
            {
                "payload": {
                    "predicate": "/email",
                    "statement": "/email = kh1@example.test",
                    "value": {"kind": "EMAIL", "value": "kh1@example.test"},
                }
            },
            {"payload": {"predicate": "/status", "statement": "/status = OPEN"}},
        ],
    }
    actions = tuple(_mask_actions(payload, {"mask-email"}))
    result = enforce_post(
        request_id="request-1",
        attempt_id="attempt-1",
        context_fingerprint="sha256:" + "a" * 64,
        m07_contract_checksum="sha256:" + "b" * 64,
        targets={"response": payload},
        actions=actions,
    )
    masked = result.transformed_output["response"]["results"]
    assert "kh1@example.test" not in str(masked)
    assert masked[1]["payload"]["statement"] == "/status = OPEN"


def test_post_enforcement_masks_the_nested_values() -> None:
    payload = _response()
    actions = tuple(_mask_actions(payload, {"mask-email"}))
    result = enforce_post(
        request_id="request-1",
        attempt_id="attempt-1",
        context_fingerprint="sha256:" + "a" * 64,
        m07_contract_checksum="sha256:" + "b" * 64,
        targets={"response": payload},
        actions=actions,
    )
    masked = result.transformed_output["response"]["results"][1]["payload"]
    assert masked["value"]["value"] != "kh1@example.test"
    assert masked["record"]["fields"]["/email"]["value"]["value"] != "kh1@example.test"
    # Phone was not under an imposed obligation: untouched.
    assert masked["record"]["fields"]["/phone"]["value"]["value"] == "+8490001138"


def test_contact_details_nested_as_text_are_masked_by_field_name() -> None:
    """Layer 2 types nested ``/buyer`` entries as TEXT; the field name still marks the contact."""
    payload = {
        "results": [
            {
                "payload": {
                    "predicate": "/buyer",
                    "statement": "/buyer = {'email': 'kh1@example.test', 'phone': '+8490003398'}",
                    "value": {
                        "kind": "OBJECT",
                        "entries": {
                            "email": {"kind": "TEXT", "value": "kh1@example.test"},
                            "phone": {"kind": "TEXT", "value": "+8490003398"},
                            "full_name": {"kind": "TEXT", "value": "Lan Vũ"},
                        },
                    },
                }
            },
            {
                "payload": {
                    "predicate": "/contact_email",
                    "value": {"kind": "TEXT", "value": "a@b.test"},
                }
            },
            {"payload": {"predicate": "/status", "value": {"kind": "TEXT", "value": "phone"}}},
        ]
    }
    actions = tuple(_mask_actions(payload, {"mask-email", "mask-phone"}))
    assert sorted(action.pointer for action in actions) == [
        "/results/0/payload/statement",
        "/results/0/payload/value/entries/email/value",
        "/results/0/payload/value/entries/phone/value",
        "/results/1/payload/value/value",
    ]
    result = enforce_post(
        request_id="request-1",
        attempt_id="attempt-1",
        context_fingerprint="sha256:" + "a" * 64,
        m07_contract_checksum="sha256:" + "b" * 64,
        targets={"response": payload},
        actions=actions,
    )
    buyer = result.transformed_output["response"]["results"][0]["payload"]
    assert "kh1@example.test" not in str(buyer) and "+8490003398" not in str(buyer)
    assert buyer["value"]["entries"]["phone"]["value"] == "***3398"
    assert buyer["value"]["entries"]["full_name"]["value"] == "Lan Vũ"
