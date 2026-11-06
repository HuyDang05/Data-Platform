"""Tenant-authorized evidence resolution port."""

from typing import Protocol

from data_platform.layer2.cleaning_normalization.public.v2 import (
    EvidenceReadRequestV1,
    EvidenceReadResponseV1,
)


class EvidenceResolverPort(Protocol):
    def read(self, request: EvidenceReadRequestV1) -> EvidenceReadResponseV1: ...


__all__ = ["EvidenceResolverPort"]
