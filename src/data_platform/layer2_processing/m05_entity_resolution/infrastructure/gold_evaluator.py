from data_platform.layer2_processing.m05_entity_resolution.domain import Metrics, evaluate


class DeterministicGoldEvaluator:
    def evaluate(
        self,
        calibration_clusters: set[str],
        held_out_clusters: set[str],
        positive: set[tuple[str, str]],
        negative: set[tuple[str, str]],
        predicted: set[tuple[str, str]],
        candidates: set[tuple[str, str]],
    ) -> Metrics:
        if calibration_clusters & held_out_clusters:
            raise ValueError("calibration and held-out clusters overlap")
        return evaluate(positive, negative, predicted, candidates)
