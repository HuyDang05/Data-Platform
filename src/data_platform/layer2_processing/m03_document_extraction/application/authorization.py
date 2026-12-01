"""Uniform tenant authorization with non-disclosing failures."""


class NotFoundOrUnauthorized(LookupError):
    """The same error is used for absent and foreign-tenant identities."""


def require_organization(requested: str, owned: str) -> None:
    if not requested or requested != owned:
        raise NotFoundOrUnauthorized("resource is unavailable")


def require_consumer(consumer_module: str) -> None:
    if consumer_module != "L2-M04":
        raise NotFoundOrUnauthorized("resource is unavailable")


__all__ = ["NotFoundOrUnauthorized", "require_consumer", "require_organization"]
