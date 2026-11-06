from data_platform.layer2.quality_review.application.queries.read_publication import (
    serving_eligible,
)


class PublicationReaderV1:
    def is_serving_eligible(self, manifest: object, revocation: object | None = None) -> bool:
        return serving_eligible(manifest, revocation)  # type: ignore[arg-type]


__all__ = ["PublicationReaderV1"]
