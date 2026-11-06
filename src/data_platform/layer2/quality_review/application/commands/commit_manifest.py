from data_platform.layer2.contracts.v3 import BatchCommitReceiptV3, FinalPublicationCommitRequestV3
from data_platform.layer2.quality_review.ports.publication import Layer3PublicationV3


def commit(
    port: Layer3PublicationV3, request: FinalPublicationCommitRequestV3
) -> BatchCommitReceiptV3:
    return port.prepare_commit(request)


__all__ = ["commit"]
