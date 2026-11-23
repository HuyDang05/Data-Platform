"""Owner implementation of the V2 query-preparation port (pinned analyzer/vocabulary/encoder).

The lexical profile is loaded once per profile root from the owned store and re-verified against
its fingerprint; a small bounded cache keeps the serving path cheap. Encoders are not
thread-safe, so dense encoding is serialized.
"""

from __future__ import annotations

import math
import threading
from collections import OrderedDict
from dataclasses import dataclass

from ...domain.lexical import (
    LexicalAnalyzer,
    LexicalProfile,
    build_folded_index,
    query_vector,
)
from ...ports.pipeline import DenseEncoderPort, PolicyCatalogPort, StoreUnitOfWorkFactory
from ...public.v2.lexical import vocabulary_root
from ...public.v2.query_preparation import (
    PreparedQueryV2,
    PreparedTermWeightV2,
    QueryPreparationError,
    QueryPreparationRequestV2,
)
from ..commands.execute_chunk_step import analyzer_from_policy

_CACHE_SIZE = 4


@dataclass(frozen=True, slots=True)
class _LoadedProfile:
    profile: LexicalProfile
    vocabulary_root: str
    index: dict[str, int]
    folded: dict[str, tuple[int, ...]]


class PrepareQuery:
    def __init__(
        self,
        uow_factory: StoreUnitOfWorkFactory,
        policies: PolicyCatalogPort,
        *,
        dense: DenseEncoderPort | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._policies = policies
        self._dense = dense
        self._profiles: OrderedDict[tuple[str, str], _LoadedProfile] = OrderedDict()
        self._lock = threading.Lock()
        self._encode_lock = threading.Lock()

    def warm(self) -> bool:
        """Load the pinned encoder ahead of the first question (a cold load can take ~30 s)."""
        encoder = self._dense
        if encoder is None:
            return False
        try:
            with self._encode_lock:
                encoder.encode_query("warm-up")
        except Exception:  # warm-up is best effort; the request path reports errors
            return False
        return True

    def dense_profile_root(self) -> str | None:
        return None if self._dense is None else self._dense.fingerprint

    def prepare(self, request: QueryPreparationRequestV2) -> PreparedQueryV2:
        if request.modality == "LEXICAL":
            return self._lexical(request)
        return self._dense_query(request)

    # -- lexical ------------------------------------------------------------------------
    def _analyzer(self, organization_id: str) -> LexicalAnalyzer:
        try:
            binding = self._policies.current(organization_id)
            document = self._policies.document(organization_id, binding.checksum)
        except Exception as error:
            raise QueryPreparationError("L2-M07-QUERY-ANALYZER-MISMATCH") from error
        return analyzer_from_policy(document)

    def _profile(self, organization_id: str, profile_root: str) -> _LoadedProfile:
        key = (organization_id, profile_root)
        with self._lock:
            cached = self._profiles.get(key)
            if cached is not None:
                self._profiles.move_to_end(key)
                return cached
        with self._uow_factory() as uow:
            row = uow.store.get("descriptors", organization_id, f"lexical-profile:{profile_root}")
        if not isinstance(row, dict):
            raise QueryPreparationError("L2-M07-QUERY-PROFILE-NOT-FOUND")
        try:
            profile = LexicalProfile(
                analyzer_root=str(row["analyzer_root"]),
                k1=float(row["k1"]),
                b=float(row["b"]),
                document_count=int(row["document_count"]),
                average_length=float(row["average_length"]),
                terms=tuple(str(item) for item in row["terms"]),
                document_frequency=tuple(int(item) for item in row["document_frequency"]),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise QueryPreparationError("L2-M07-QUERY-PROFILE-MISMATCH") from error
        if profile.fingerprint != profile_root:
            raise QueryPreparationError("L2-M07-QUERY-PROFILE-MISMATCH")
        loaded = _LoadedProfile(
            profile,
            vocabulary_root(list(profile.terms), list(profile.document_frequency)),
            profile.index(),
            build_folded_index(profile),
        )
        with self._lock:
            self._profiles[key] = loaded
            while len(self._profiles) > _CACHE_SIZE:
                self._profiles.popitem(last=False)
        return loaded

    def _lexical(self, request: QueryPreparationRequestV2) -> PreparedQueryV2:
        loaded = self._profile(request.organization_id, request.expected_profile_root)
        profile = loaded.profile
        if (
            loaded.vocabulary_root != request.expected_vocabulary_root
            or profile.analyzer_root != request.expected_analyzer_root
        ):
            raise QueryPreparationError("L2-M07-QUERY-PROFILE-MISMATCH")
        analyzer = self._analyzer(request.organization_id)
        if analyzer.root != profile.analyzer_root:
            # The approved analyzer moved on; the served index was built with another one.
            raise QueryPreparationError("L2-M07-QUERY-ANALYZER-MISMATCH")
        vector = query_vector(
            profile,
            analyzer.analyze(request.text, query=True),
            index=loaded.index,
            folded_index=loaded.folded,
        )
        weights = tuple(
            PreparedTermWeightV2(term_id=term, weight=weight)
            for term, weight in sorted(vector.weights.items())
        )
        if len(weights) > 1000:
            raise QueryPreparationError("L2-M07-QUERY-INVALID")
        return PreparedQueryV2(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            modality="LEXICAL",
            status="PREPARED" if weights else "NO_KNOWN_TERMS",
            profile_root=request.expected_profile_root,
            analyzer_root=profile.analyzer_root,
            vocabulary_root=loaded.vocabulary_root,
            weights=weights,
            matched_term_count=len(vector.matched_terms),
            unknown_term_count=len(vector.unknown_terms),
        )

    # -- dense --------------------------------------------------------------------------
    def _dense_query(self, request: QueryPreparationRequestV2) -> PreparedQueryV2:
        encoder = self._dense
        if encoder is None:
            raise QueryPreparationError("L2-M07-QUERY-DENSE-NOT-READY")
        if encoder.fingerprint != request.expected_profile_root:
            raise QueryPreparationError("L2-M07-QUERY-PROFILE-MISMATCH")
        with self._encode_lock:
            raw = tuple(float(item) for item in encoder.encode_query(request.text))
        if len(raw) != encoder.dimension or any(not math.isfinite(item) for item in raw):
            raise QueryPreparationError("L2-M07-QUERY-INVALID")
        norm = math.sqrt(sum(item * item for item in raw))
        if norm == 0:
            raise QueryPreparationError("L2-M07-QUERY-INVALID")
        return PreparedQueryV2(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            modality="DENSE",
            status="PREPARED",
            profile_root=request.expected_profile_root,
            model_id=encoder.profile_id,
            values=tuple(item / norm for item in raw),
        )


__all__ = ["PrepareQuery"]
