"""L3-M02 application commands and queries; they depend only on domain, ports and public DTOs."""

from .apply_visibility import ApplyVectorVisibility
from .describe_profiles import DescribeServingProfiles
from .materialize_page import WriteVectorPage
from .project_hits import denied_response, project_hits
from .read_chunk_content import ReadChunkContent
from .reconcile_artifact import ReconcileArtifact, ReconciliationOutcome
from .search_common import ResolvedSearch, SearchContext
from .search_dense import SearchDense, needs_exact_fallback
from .search_lexical import SearchLexical

__all__ = [
    "ApplyVectorVisibility",
    "DescribeServingProfiles",
    "ReadChunkContent",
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
