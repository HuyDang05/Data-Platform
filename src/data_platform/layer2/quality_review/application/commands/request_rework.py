from data_platform.layer2.quality_review.domain.rework import ReworkLineage


def request(lineage: ReworkLineage, action: str, content_changed: bool) -> ReworkLineage:
    return lineage.consume(action, content_changed)


__all__ = ["request"]
