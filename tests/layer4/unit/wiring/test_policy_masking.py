"""POST masking of contact details nested anywhere in a composed response."""

from __future__ import annotations

from data_platform.layer4.access_policy.application.enforce_post import enforce_post
from data_platform.layer4.wiring.policy import _mask_actions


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
