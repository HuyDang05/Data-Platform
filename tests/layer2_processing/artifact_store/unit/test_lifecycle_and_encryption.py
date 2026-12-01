import pytest

from data_platform.layer2_processing.artifact_store.application.lifecycle import (
    publication_gate,
    readable,
    require_transition,
)
from data_platform.layer2_processing.artifact_store.infrastructure.encryption import (
    EncryptedContent,
    EnvelopeCipher,
)
from data_platform.layer2_processing.contracts.v2 import (
    ArtifactLifecycleState,
    Layer2PublicationState,
)


def test_envelope_encryption_round_trip_and_tamper_failure() -> None:
    cipher = EnvelopeCipher(b"k" * 32, "test-key-v1")
    encrypted = cipher.encrypt(b"synthetic artifact", aad=b"tenant-bound-aad")

    assert encrypted.ciphertext != b"synthetic artifact"
    assert cipher.decrypt(encrypted, aad=b"tenant-bound-aad") == b"synthetic artifact"
    tampered = EncryptedContent(encrypted.ciphertext[:-1] + b"x", encrypted.metadata)
    with pytest.raises(ValueError, match="CIPHERTEXT-CHECKSUM"):
        cipher.decrypt(tampered, aad=b"tenant-bound-aad")


def test_lifecycle_and_final_publication_fail_closed() -> None:
    require_transition(ArtifactLifecycleState.STAGED, ArtifactLifecycleState.VERIFIED)
    with pytest.raises(ValueError, match="TRANSITION-DENIED"):
        require_transition(ArtifactLifecycleState.STAGED, ArtifactLifecycleState.VISIBLE)
    assert not readable(ArtifactLifecycleState.STAGED)
    assert (
        publication_gate(frozenset({"L2-M01", "L2-M02", "L2-M03", "L2-M04", "L2-M05"}))
        == Layer2PublicationState.BLOCKED_INCOMPLETE_LAYER2
    )
    assert (
        publication_gate(frozenset(f"L2-M0{index}" for index in range(1, 9)))
        == Layer2PublicationState.READY_FOR_FINAL_PUBLICATION
    )
