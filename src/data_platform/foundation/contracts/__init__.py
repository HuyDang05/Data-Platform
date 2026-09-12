"""Public, versioned contracts owned by the foundation module.

Consumers outside ``foundation`` import from this package, never from its persistence,
repository, queue, API, or worker implementations.
"""

from data_platform.foundation.contracts.health import (
    ApplicationBuild,
    DependencyCheck,
    HealthChecks,
    HealthObservation,
    HealthScope,
)
from data_platform.foundation.contracts.smoke import (
    API_PRODUCER,
    CONTRACT_VERSION,
    WORKER_PRODUCER,
    IdempotencyKey,
    SmokeFailure,
    SmokePayload,
    SmokeResult,
    SmokeRunRequest,
    SmokeRunResponse,
    SmokeTaskMessageV1,
)

__all__ = [
    "API_PRODUCER",
    "CONTRACT_VERSION",
    "WORKER_PRODUCER",
    "ApplicationBuild",
    "DependencyCheck",
    "HealthChecks",
    "HealthObservation",
    "HealthScope",
    "IdempotencyKey",
    "SmokeFailure",
    "SmokePayload",
    "SmokeResult",
    "SmokeRunRequest",
    "SmokeRunResponse",
    "SmokeTaskMessageV1",
]
