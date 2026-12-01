from data_platform.layer2_processing.m05_entity_resolution.domain import (
    Conflict,
    Decision,
    Feature,
    Thresholds,
    aggregate,
    decide,
)


class ScoreCandidate:
    def __call__(
        self,
        candidate_id: str,
        version: int,
        features: tuple[Feature, ...],
        conflicts: tuple[Conflict, ...],
        thresholds: Thresholds,
        *,
        minimum_evidence: bool,
    ) -> Decision:
        score, _ = aggregate(features)
        return decide(
            candidate_id, version, score, conflicts, thresholds, minimum_evidence=minimum_evidence
        )
