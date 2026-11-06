from data_platform.layer2.quality_review.infrastructure.messaging.routes import ROUTES


def registered_operations() -> tuple[str, ...]:
    return tuple(sorted(ROUTES))


__all__ = ["registered_operations"]
