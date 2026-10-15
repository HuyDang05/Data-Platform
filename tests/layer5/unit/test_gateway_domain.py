from data_platform.layer5.management_gateway.domain import require_page_size, sanitize_projection


def test_redacts_secret_fields_recursively() -> None:
    assert sanitize_projection({"safe": 1, "nested": {"token": "canary"}}) == {
        "safe": 1,
        "nested": {"token": "[REDACTED]"},
    }


def test_page_size_is_bounded() -> None:
    assert require_page_size(200) == 200
