"""Normalize validation facts without owning M03 run state."""

from uuid import UUID

from data_platform.layer1.connector_adapters.contracts.v1 import (
    Availability,
    ErrorCategory,
    NormalizedAdapterErrorV1,
    TechnicalValidationV1,
    ValidationFactV1,
    ValidationOperation,
    ValidationOutcome,
)
from data_platform.layer1.connector_adapters.domain.descriptors import AdapterPin
from data_platform.layer1.connector_adapters.domain.errors import AdapterFailure

from .models import pin_to_contract
from .ports import ValidationProviderFact


def normalize_validation(
    *,
    pin: AdapterPin,
    source_id: UUID,
    config_version_id: UUID,
    operation: ValidationOperation,
    facts: tuple[ValidationProviderFact, ...],
    failure: AdapterFailure | None = None,
) -> TechnicalValidationV1:
    error = None
    outcome = ValidationOutcome.SUCCEEDED
    if failure is not None:
        outcome = (
            ValidationOutcome.CANCELLED
            if failure.category.value == "CANCELLED"
            else ValidationOutcome.FAILED
        )
        error = NormalizedAdapterErrorV1(
            code=failure.code,
            category=ErrorCategory(failure.category.value),
            retryable=failure.retryable,
            message=failure.message,
            operation=failure.operation,
            attempt=failure.attempt,
            cause_fingerprint=failure.cause_fingerprint,
            provider_status=failure.provider_status,
        )
    normalized = tuple(
        ValidationFactV1(name=fact.name, status=Availability(fact.status), detail=fact.detail)
        for fact in sorted(facts, key=lambda item: item.name)
    )
    return TechnicalValidationV1(
        adapter_pin=pin_to_contract(pin),
        source_id=source_id,
        config_version_id=config_version_id,
        operation=operation,
        outcome=outcome,
        facts=normalized,
        error=error,
    )
