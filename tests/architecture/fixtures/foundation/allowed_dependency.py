"""Synthetic foundation adapter using only its allowed inward dependencies."""

from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.foundation.contracts import HealthObservation
from data_platform.shared.kernel.clock import Clock

__architecture_module__ = "data_platform.foundation.api.synthetic"
__all__ = ["Clock", "GetHealth", "HealthObservation"]
