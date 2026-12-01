import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m07_chunking_embedding.public.v1 import M07CapabilityV1


def test_unavailable_capability_is_explicit_and_never_final() -> None:
    capability = M07CapabilityV1(available=False, blocking_reasons=("PROFILE_MISSING",))
    assert capability.final_publication_available is False


def test_available_capability_needs_exact_profiles() -> None:
    with pytest.raises(ValidationError):
        M07CapabilityV1(available=True, execution_kind="REAL_MODEL")
