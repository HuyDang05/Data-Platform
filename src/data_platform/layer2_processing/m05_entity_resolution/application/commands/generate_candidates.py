from data_platform.layer2_processing.m05_entity_resolution.domain import (
    BlockHit,
    CandidateSeed,
    generate_candidates,
)


class GenerateCandidates:
    def __call__(self, hits: list[BlockHit], limit: int) -> tuple[CandidateSeed, ...]:
        return generate_candidates(hits, max_candidates=limit)
