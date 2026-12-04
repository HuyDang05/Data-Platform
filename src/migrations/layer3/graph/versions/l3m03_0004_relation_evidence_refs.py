"""Relation versions publish their evidence reference ids, like entity versions already do.

Until now a relation version stored only ``evidence_root``, so ``GraphEdgeV1`` could not name what
proves an edge and L4 kept every relation as an evidence gap. The write contract has always sent
``EvidencePointerV1(evidence_root, reference_ids=(relation_id,))`` (the sealed L2-M05 relation
record, the only producer being ``M05GraphPageSource``); the writer simply dropped the ids.

The backfill restores exactly that value on rows written before this version. It only fills an
absent property (``IS NULL``), never rewrites one, so a re-run converges and immutable versions
keep their identity (``relation_checksum`` and memberships are untouched).
"""

STATEMENTS = (
    "MATCH (rv:GraphRelationVersion) WHERE rv.evidence_reference_ids IS NULL "
    "SET rv.evidence_reference_ids = [rv.relation_id]",
    "MATCH (d:GraphDeferredRelation) WHERE d.evidence_reference_ids IS NULL "
    "SET d.evidence_reference_ids = [d.relation_id]",
)

__all__ = ["STATEMENTS"]
