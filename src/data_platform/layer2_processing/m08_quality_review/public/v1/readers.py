from data_platform.layer2_processing.m08_quality_review.application.queries.read_quality_review import (
    safe_review_projection,
)


class QualityReviewReaderV1:
    def project(self, task: object, effect: object, wait_set: object) -> dict[str, object]:
        return safe_review_projection(task, effect, wait_set)  # type: ignore[arg-type]


__all__ = ["QualityReviewReaderV1"]
