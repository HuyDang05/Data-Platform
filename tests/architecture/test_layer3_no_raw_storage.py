"""TC-L3-011 (static): Layer 3 holds only M08-published artifact versions, never raw source data.

Two structural facts make raw storage impossible without a visible change:
1. Layer 3 code depends on Layer 1/2 only through the *public* contracts of the producers whose
   outputs M08 publishes (M04..M08); it cannot read raw envelopes (M02), extraction batches
   (M03) or Layer 1 source content.
2. Every Layer 3 table that carries content (text, body, record fields, vectors) also carries the
   identity of the published artifact version it was materialized from.
The runtime counterpart (no content row outside a manifest membership) is in
``tests/system/test_document_journey.py``.
"""

import ast
import importlib
import re

import pytest
from sqlalchemy import MetaData
from tests.reporting.catalog import ROOT

pytestmark = [
    pytest.mark.architecture,
    pytest.mark.tc("TC-L3-011"),
    pytest.mark.req("NFR-02"),
]

LAYER3 = ROOT / "src/data_platform/layer3_storage"
ALLOWED_PRODUCERS = {
    "m04_cleaning_normalization",
    "m05_entity_resolution",
    "m06_semantic_enrichment",
    "m07_chunking_embedding",
    "m08_quality_review",
}
MODELS = [
    "data_platform.layer3_storage.m01_curated_store.infrastructure.db.models",
    "data_platform.layer3_storage.m02_vector_index.infrastructure.db.models",
    "data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models",
]
CONTENT_COLUMNS = {"text", "body", "fields", "text_masked", "embedding"}
#: Raw content would surface as raw_* columns, byte/blob payloads or an original copy of content.
RAW_COLUMN = re.compile(r"(^|_)raw(_|$)|bytes$|blob|^original_(content|text|payload|document)")


def layer3_tables() -> list:
    tables = {}
    for name in MODELS:
        module = importlib.import_module(name)
        for value in vars(module).values():
            metadata = value if isinstance(value, MetaData) else getattr(value, "metadata", None)
            if isinstance(metadata, MetaData):
                tables.update({table.fullname: table for table in metadata.sorted_tables})
    return list(tables.values())


def test_layer3_imports_only_public_contracts_of_published_producers() -> None:
    offenders = []
    for path in LAYER3.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8-sig"))):
            if not isinstance(node, ast.ImportFrom) or not node.module:
                continue
            parts = node.module.split(".")
            layer1 = parts[:2] == ["data_platform", "layer1_integration"]
            private_layer2 = parts[:2] == ["data_platform", "layer2_processing"] and (
                len(parts) < 4 or parts[2] not in ALLOWED_PRODUCERS or parts[3] != "public"
            )
            if layer1 or private_layer2:
                offenders.append(f"{path.name}: {node.module}")
    assert not offenders, offenders


def test_layer3_schema_has_no_raw_columns_and_binds_content_to_artifact_versions() -> None:
    tables = layer3_tables()
    assert len(tables) >= 40, "Layer 3 table inventory unexpectedly small"
    raw = [
        f"{table.fullname}.{column.name}"
        for table in tables
        for column in table.columns
        if RAW_COLUMN.search(column.name)
    ]
    assert not raw, raw
    unbound = []
    for table in tables:
        names = {column.name for column in table.columns}
        if names & CONTENT_COLUMNS and not (
            {"artifact_version"} <= names or {"chunk_version", "chunk_checksum"} <= names
        ):
            unbound.append(table.fullname)
    assert not unbound, unbound
