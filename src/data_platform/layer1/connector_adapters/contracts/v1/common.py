"""Shared strict values for the reviewed L1-M02 v1 contracts."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class StrictContract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SourceType(StrEnum):
    POSTGRESQL = "POSTGRESQL"
    MONGODB = "MONGODB"
    S3_COMPATIBLE = "S3_COMPATIBLE"
    GOOGLE_DRIVE = "GOOGLE_DRIVE"
    REST_OPENAPI = "REST_OPENAPI"
    MCP_SERVER = "MCP_SERVER"


class AdapterPinV1(StrictContract):
    key: str = Field(min_length=1)
    version: str = Field(min_length=1)
    checksum: str = Field(pattern=r"^[a-f0-9]{64}$")
