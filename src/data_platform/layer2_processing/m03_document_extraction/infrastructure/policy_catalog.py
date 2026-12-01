"""Immutable registered M03 extraction policy catalog."""

from data_platform.layer2_processing.m03_document_extraction.domain import ExtractionPolicy


class ExtractionPolicyCatalog:
    def __init__(self) -> None:
        policy = ExtractionPolicy()
        self._policies = {(policy.policy_id, policy.version): policy}

    def resolve(self, policy_id: str, policy_version: str) -> ExtractionPolicy:
        try:
            return self._policies[(policy_id, policy_version)]
        except KeyError as error:
            raise ValueError("unknown immutable M03 policy") from error


__all__ = ["ExtractionPolicyCatalog"]
