# Layer 1 migration versions

Status: **NOT_IMPLEMENTED**. The reset baseline has no Layer 1 business migration. The first
revision in this clean `layer1_integration` namespace may be created only by L1-M01 after its
data model and migration plan are approved. Legacy revisions are available at
`pre-architecture-reset-c6713968` and must not be renamed into this chain.


## l1m03_0002

`l1m03_0002_review_publication_artefacts.py` adds durable HITL review history, optimistic candidate
decision versions and organization-bound immutable artefacts. It is forward-only after
`l1m03_0001`; deployment evidence must exercise both an empty database and upgrade from the prior
head before production rollout.
