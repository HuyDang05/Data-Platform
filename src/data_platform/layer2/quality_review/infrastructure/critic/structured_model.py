from data_platform.layer2.quality_review.domain.critic import CriticFinding


class StructuredCriticAdapter:
    execution_kind = "TEST_FAKE"

    def __init__(self, findings: tuple[CriticFinding, ...] = ()) -> None:
        self.findings = findings

    def find(self, target_set_ref: str, report_ref: str, budget: int) -> tuple[CriticFinding, ...]:
        if budget <= 0:
            return ()
        return self.findings


__all__ = ["StructuredCriticAdapter"]
