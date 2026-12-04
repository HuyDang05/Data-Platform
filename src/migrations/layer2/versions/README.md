# Layer 2 processing migration versions

This is the independent `layer2_processing` namespace with version table
`alembic_version_layer2`. It intentionally contains no revision: foundation owns no business
tables. The first migration may be added only by the owning module after its spec and data model
are approved. Legacy Layer 2 revisions must not be copied or renamed into this chain.
