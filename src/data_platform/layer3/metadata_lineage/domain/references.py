from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class AvailableValue:
    availability: Literal["PRESENT", "NOT_PROVIDED", "NOT_APPLICABLE"]
    value: str | None = None

    def __post_init__(self) -> None:
        if (self.availability == "PRESENT") != (self.value is not None):
            raise ValueError("SOURCE_AVAILABILITY_MISMATCH")

    @classmethod
    def present(cls, value: str) -> "AvailableValue":
        return cls("PRESENT", value)

    @classmethod
    def not_provided(cls) -> "AvailableValue":
        return cls("NOT_PROVIDED")

    @classmethod
    def not_applicable(cls) -> "AvailableValue":
        return cls("NOT_APPLICABLE")


@dataclass(frozen=True, slots=True)
class SourceReference:
    organization_id: str
    source_reference_id: str
    provider: Literal["GOOGLE_DRIVE", "MONGODB"]
    source_asset_id: str
    file_id: AvailableValue
    revision_id: AvailableValue
    modified_time: AvailableValue
    provider_checksum: AvailableValue
    collection: AvailableValue
    document_id: AvailableValue

    @classmethod
    def drive(
        cls,
        organization_id: str,
        reference_id: str,
        asset_id: str,
        file_id: str,
        revision_id: AvailableValue,
        modified_time: AvailableValue,
        provider_checksum: AvailableValue,
    ) -> "SourceReference":
        return cls(
            organization_id,
            reference_id,
            "GOOGLE_DRIVE",
            asset_id,
            AvailableValue.present(file_id),
            revision_id,
            modified_time,
            provider_checksum,
            AvailableValue.not_applicable(),
            AvailableValue.not_applicable(),
        )

    @classmethod
    def mongo(
        cls,
        organization_id: str,
        reference_id: str,
        asset_id: str,
        collection: str,
        document_id: str,
    ) -> "SourceReference":
        na = AvailableValue.not_applicable()
        return cls(
            organization_id,
            reference_id,
            "MONGODB",
            asset_id,
            na,
            na,
            na,
            AvailableValue.not_provided(),
            AvailableValue.present(collection),
            AvailableValue.present(document_id),
        )


__all__ = ["AvailableValue", "SourceReference"]
