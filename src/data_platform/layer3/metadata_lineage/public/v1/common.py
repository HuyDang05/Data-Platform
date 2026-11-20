"""Strict shared values for the L3-M04 V1 boundary."""

from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


class StrictPublicContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


Sha256 = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Text = Annotated[str, StringConstraints(min_length=1, max_length=512)]
OrganizationId = Annotated[str, StringConstraints(min_length=1, max_length=64)]


class Availability(StrEnum):
    PRESENT = "PRESENT"
    NOT_PROVIDED = "NOT_PROVIDED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


__all__ = ["Availability", "OrganizationId", "Sha256", "StrictPublicContract", "Text"]
