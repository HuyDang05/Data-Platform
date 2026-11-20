"""Runtime facade for the M07 V2 materialization reader over the owned ``m07_*`` store."""

from __future__ import annotations

from collections.abc import Callable

from ..application.queries.read_materialization import ReadMaterialization
from ..ports.pipeline import StoreUnitOfWorkFactory
from ..public.v2.common import MaterializationAuthorizationV2
from ..public.v2.reader import AuthorizedMaterializationReaderV2, default_materialization_policy


def build_materialization_reader(
    uow_factory: StoreUnitOfWorkFactory,
    *,
    authorize: Callable[[MaterializationAuthorizationV2, str], None] = (
        default_materialization_policy
    ),
) -> AuthorizedMaterializationReaderV2:
    """Exact loaders for all six V2 operations behind the fail-closed authorized facade."""
    query = ReadMaterialization(uow_factory)
    return AuthorizedMaterializationReaderV2(
        authorize=authorize,
        loaders={
            "READ_CHUNK_PAGE": query.read_chunk_page,
            "OPEN_MASKED_TEXT": query.open_masked_text,
            "RESOLVE_EMBEDDING_SET": query.resolve_embedding_set,
            "READ_EMBEDDING_PAGE": query.read_embedding_page,
            "OPEN_DENSE_PAYLOAD": query.open_dense_payload,
            "READ_LEXICAL_PROFILE": query.read_lexical_profile,
        },
    )


__all__ = ["build_materialization_reader"]
