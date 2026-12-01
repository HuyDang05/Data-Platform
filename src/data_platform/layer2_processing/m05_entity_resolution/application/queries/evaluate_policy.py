from data_platform.layer2_processing.m05_entity_resolution.domain import Metrics, evaluate


class EvaluatePolicy:
    def __call__(
        self,
        positive: set[tuple[str, str]],
        negative: set[tuple[str, str]],
        predicted: set[tuple[str, str]],
        candidates: set[tuple[str, str]],
    ) -> Metrics:
        return evaluate(positive, negative, predicted, candidates)
