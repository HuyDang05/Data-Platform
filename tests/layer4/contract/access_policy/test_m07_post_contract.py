from data_platform.layer4.context_evidence_composer.public.v1.context import ComposedContextV1


def test_m07_contract_exposes_authority_and_contract_bindings() -> None:
    assert "authorization_context_fingerprint" in ComposedContextV1.model_fields
    assert "contract_checksum" in ComposedContextV1.model_fields
