from data_platform.layer2.publication.infrastructure.final_publication_v3 import (
    FinalPublicationBridgeV3,
)


class M08PublicationAdapter(FinalPublicationBridgeV3):
    """M08-facing alias; business decisions remain in M08 application/domain."""


__all__ = ["M08PublicationAdapter"]
