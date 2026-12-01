import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.validation import (
    VALIDATION_ORDER,
    ValidationStep,
    normalize_failure,
    should_retry,
    step_outcomes,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.values import ObservedHealth


@pytest.mark.unit
def test_seven_steps_short_circuit_and_health_mapping() -> None:
    assert len(VALIDATION_ORDER) == 7
    outcomes = step_outcomes(ValidationStep.TLS_HANDSHAKE)
    assert [status for _, status in outcomes] == ["PASSED"] * 3 + ["FAILED"] + ["SKIPPED"] * 3
    failure = normalize_failure("TLS_FAILED")
    assert failure.health is ObservedHealth.TLS_FAILED
    assert not should_retry(failure, attempt=1, max_attempts=3)
    assert should_retry(normalize_failure("NETWORK_TIMEOUT"), attempt=1, max_attempts=3)
