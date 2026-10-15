"""M01-owned adapter for the shared atomic M01/M03 SQL transaction."""

from .m03_gateway import SqlM03SourcePublicationParticipant


class SqlSourcePublicationParticipant(SqlM03SourcePublicationParticipant):
    """Stable adapter name for the M01-owned publication implementation."""


__all__ = ["SqlSourcePublicationParticipant"]
