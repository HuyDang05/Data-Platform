"""L3-M02 application commands and queries; they depend only on domain, ports and public DTOs."""

from .apply_visibility import ApplyVectorVisibility
from .materialize_page import WriteVectorPage
from .project_hits import denied_response, project_hits
from .reconcile_artifact import ReconcileArtifact, ReconciliationOutcome
from .search_common import ResolvedSearch, SearchContext
from .search_dense import SearchDense, needs_exact_fallback
from .search_lexical import SearchLexical

__all__ = [
    "ApplyVectorVisibility",
    "ReconcileArtifact",
    "ReconciliationOutcome",
    "ResolvedSearch",
    "SearchContext",
    "SearchDense",
    "SearchLexical",
    "WriteVectorPage",
    "denied_response",
    "needs_exact_fallback",
    "project_hits",
]
