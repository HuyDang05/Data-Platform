"""Plan catalogue and reviewed file-level links; mapping is not a claim of full coverage."""

import ast
import csv
import re
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Each entry links existing assertions to a plan condition. Unmapped conditions remain visible.
LINKS = {
    "test_publication.py": ["TC-L1-012", "TC-L1-013"],
    "test_classification.py": ["TC-L1-013"],
    "test_artefacts.py": ["TC-L1-014", "TC-L1-015"],
    "test_semantic_enrichment_gate.py": ["TC-L2-009"],
    "test_quality_review_gate.py": ["TC-L2-009"],
    "test_chunking_embedding_gate.py": ["TC-L2-009"],
    "test_manual_entity_resolution_gate.py": ["TC-L2-008"],
    "test_snapshots.py": [],  # ambiguous across layers; handled below
}
MODULE_LINKS = {
    "layer1_integration/m01_source_registry": {
        "test_registration.py": ["TC-L1-001", "TC-L1-002"],
        "test_sources.py": ["TC-L1-001", "TC-L1-002", "TC-L1-003"],
        "test_lifecycle.py": ["TC-L1-003"],
        "test_idempotency.py": ["TC-L1-006", "TC-L1-007"],
        "test_config_versions.py": ["TC-L1-005"],
        "test_outbox.py": ["TC-L1-016"],
    },
    "layer2_processing/m01_processing_workflow": {
        "test_intake.py": ["TC-L2-001"],
        "test_snapshots.py": ["TC-L2-002"],
        "test_steps.py": ["TC-L2-003", "TC-L2-005", "TC-L2-006"],
        "test_control_run.py": ["TC-L2-004"],
        "test_error_policy.py": ["TC-L2-007"],
        "test_apply_step_status.py": ["TC-REL-005"],
        "test_messaging.py": ["TC-REL-004"],
    },
    "layer2_processing/m02_ingestion": {
        "test_batches.py": ["TC-L2-010"],
        "test_bson_values.py": ["TC-L2-010"],
    },
    "layer2_processing/m03_document_extraction": {
        "test_pdf_parser.py": ["TC-L2-011", "TC-L2-012"],
        "test_docx_parser.py": ["TC-L2-011", "TC-L2-012"],
        "test_text_parser.py": ["TC-L2-011", "TC-L2-012"],
    },
    "layer2_processing/m04_cleaning_normalization": {
        "test_canonicalization.py": ["TC-L2-013", "TC-L2-014"],
        "test_values.py": ["TC-L2-014"],
        "test_duplicates.py": ["TC-L2-015"],
    },
    "layer2_processing/m05_entity_resolution": {
        "test_runtime_engine.py": ["TC-L2-016", "TC-L2-017"],
        "test_gold_evaluation.py": ["TC-L2-018"],
        "test_review_decisions.py": ["TC-L2-017"],
    },
    "layer2_processing/m06_semantic_enrichment": {
        "test_evidence_gates.py": ["TC-L2-019"],
        "test_model_assist.py": ["TC-L2-020"],
    },
    "layer2_processing/m07_chunking_embedding": {
        "test_deterministic_chunking.py": ["TC-L2-021"],
        "test_vectors.py": ["TC-L2-023"],
        "test_low_value.py": ["TC-L2-022"],
    },
    "layer2_processing/m08_quality_review": {
        "test_quality_rules.py": ["TC-L2-024"],
        "test_record_quality.py": ["TC-L2-024"],
        "test_run_quality.py": ["TC-L2-024"],
        "test_manifest_composition.py": ["TC-L2-025", "TC-L2-026"],
        "test_review_tasks.py": ["TC-L2-027", "TC-L2-028"],
        "test_publication_lifecycle.py": ["TC-L2-029"],
    },
    "layer3_storage/m04_metadata_lineage": {
        "test_route_bundles.py": ["TC-L3-002"],
        "test_publish_heads.py": ["TC-L3-003"],
        "test_source_resolution.py": ["TC-L3-006"],
        "test_manifest_sync.py": ["TC-L3-001", "TC-L3-004", "TC-L3-005"],
    },
    "layer3_storage/m02_vector_index": {
        "test_exact_search.py": ["TC-L3-007"],
        "test_hnsw.py": ["TC-L3-008"],
    },
    "layer3_storage/m03_knowledge_graph": {
        "test_materialization.py": ["TC-L3-009"],
        "test_resync.py": ["TC-L3-010"],
    },
    "layer4_access/m01_unified_access": {
        "test_execute_query_ordering.py": ["TC-L4-001"],
        "test_limits.py": ["TC-L4-002"],
        "test_snapshots.py": ["TC-L4-005"],
    },
    "layer4_access/m07_context_evidence_composer": {
        "test_fusion.py": ["TC-L4-006"],
        "test_rrf.py": ["TC-L4-006"],
        "test_evidence.py": ["TC-L4-007"],
    },
    "layer4_access/m08_access_policy": {
        "test_precheck.py": ["TC-L4-003"],
        "test_postcheck.py": ["TC-L4-004"],
    },
}


_EXTRA_LINKS = {
    "layer1_integration/m01_source_registry": {
        "test_register_source.py": ["TC-L1-001", "TC-L1-002", "TC-L1-006", "TC-L1-007"],
        "test_version_and_update.py": ["TC-L1-004"],
        "test_configuration.py": ["TC-L1-005"],
        "test_publish.py": ["TC-L1-005"],
        "test_atomicity_and_recovery.py": ["TC-L1-016"],
    },
    "layer1_integration/m03_validation_discovery": {
        "test_validation.py": ["TC-L1-008"],
        "test_discovery.py": ["TC-L1-009"],
        "test_runs.py": ["TC-L1-010", "TC-L1-011"],
        "test_budgets.py": ["TC-L1-010"],
    },
    "layer2_processing/m01_processing_workflow": {
        "test_manual_entity_resolution_gate.py": ["TC-L2-008"],
        "test_semantic_enrichment_gate.py": ["TC-L2-009"],
        "test_chunking_embedding_gate.py": ["TC-L2-009"],
        "test_quality_review_gate.py": ["TC-L2-009"],
    },
    "layer4_access/m04_semantic_retriever": {
        "test_rrf_fusion.py": ["TC-L4-006"],
        "test_deadline_retry_and_cancellation.py": ["TC-L4-009"],
    },
    "layer4_access/m01_unified_access": {
        "test_cursor_codec.py": ["TC-L4-008"],
        "test_release_revalidation.py": ["TC-L4-004"],
        "test_cursor_binding.py": ["TC-L4-008"],
        "test_rest_surface.py": ["TC-L4-010"],
    },
    "layer4_access/m07_context_evidence_composer": {
        "test_compose_evidence.py": ["TC-L4-007"],
        "test_evidence_variants.py": ["TC-L4-007"],
    },
    "layer4_access/m08_access_policy": {
        "test_pre_authorize.py": ["TC-L4-003"],
        "test_revalidation.py": ["TC-L4-004"],
    },
    "layer4_access/wiring": {"test_safe_audit_journal.py": ["TC-L4-012"]},
    "layer4_access/m06_metadata_lineage_retriever": {"test_retrieve_lineage.py": ["TC-L4-011"]},
    "layer5_management/m01_management_gateway": {
        "test_management_identity.py": ["TC-L5-002"],
        "test_control_plane_read_routes.py": ["TC-L5-001", "TC-L5-003"],
        "test_read_cache.py": ["TC-L5-005"],
        "test_management_gateway_api.py": ["TC-L5-001", "TC-L5-003", "TC-L5-004"],
    },
    "layer2_processing/artifact_store": {
        "test_lifecycle_and_encryption.py": ["TC-SEC-004"],
        "test_durable_artifact_service.py": ["TC-SEC-009"],
    },
}
for _module, _files in _EXTRA_LINKS.items():
    MODULE_LINKS.setdefault(_module, {}).update(_files)


@cache
def catalogue() -> dict[str, dict]:
    entries = {}
    for line in (ROOT / "tests/TEST_PLAN.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("| TC-"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        tc = cells[0]
        entries[tc] = dict(
            tc=tc,
            suite=tc.split("-")[1],
            description=cells[1],
            requirements=re.findall(r"(?:FR|NFR)-\d{2}", line),
            priority="C" if "| C |" in line else "T",
        )
    return entries


def infer(path: Path) -> tuple[list[str], list[str]]:
    relative = path.relative_to(ROOT / "tests").as_posix()
    ids = []
    if "layer1_integration/m03_validation_discovery/" in relative:
        ids.extend(LINKS.get(path.name, []))
    for module, names in MODULE_LINKS.items():
        if relative.startswith(module + "/"):
            ids.extend(names.get(path.name, []))
    if relative.startswith("architecture/"):
        ids.append("TC-ARC-001")
    if "/contract/" in relative and "schema" in path.name:
        ids.append("TC-ARC-003")
    if "/contract/" in relative and "compatibility" in path.name:
        ids.append("TC-ARC-005")
    if "isolation" in path.name or ("tenant" in path.name and "/security/" in relative):
        ids.append("TC-SEC-006")
    if "injection" in path.name:
        ids.append("TC-SEC-007")
    if "secret" in path.name or "redaction" in path.name:
        ids.append("TC-SEC-005")
    if path.name == "test_encrypted_credential_vault.py":
        ids.append("TC-SEC-009")
    if (
        relative.startswith("layer2_processing/m02_ingestion/")
        and path.name == "test_consume_step.py"
    ):
        ids.append("TC-L2-030")
    if relative.startswith("layer4_access/m06_metadata_lineage_retriever/") and path.name in {
        "test_trace_lineage.py",
        "test_read_catalog.py",
    }:
        ids.append("TC-L4-011")
    catalog = catalogue()
    req = sorted({r for tc in ids for r in catalog.get(tc, {}).get("requirements", [])})
    return sorted(set(ids)), req


def inventory() -> list[dict]:
    rows = []
    for path in sorted((ROOT / "tests").rglob("test_*.py")):
        if "reports" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        ids, req = infer(path)
        for assignment in tree.body:
            if isinstance(assignment, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "pytestmark" for t in assignment.targets
            ):
                for dec in ast.walk(assignment.value):
                    if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                        values = [
                            a.value
                            for a in dec.args
                            if isinstance(a, ast.Constant) and isinstance(a.value, str)
                        ]
                        if dec.func.attr == "tc":
                            ids.extend(values)
                        if dec.func.attr == "req":
                            req.extend(values)
        for node in ast.walk(tree):
            if not isinstance(
                node, (ast.FunctionDef, ast.AsyncFunctionDef)
            ) or not node.name.startswith("test_"):
                continue
            own_ids, own_req = list(ids), list(req)
            for dec in node.decorator_list:
                if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute):
                    values = [
                        a.value
                        for a in dec.args
                        if isinstance(a, ast.Constant) and isinstance(a.value, str)
                    ]
                    if dec.func.attr == "tc":
                        own_ids.extend(values)
                    if dec.func.attr == "req":
                        own_req.extend(values)
            parts = path.relative_to(ROOT / "tests").parts
            level = next(
                (
                    p
                    for p in parts
                    if p
                    in {
                        "unit",
                        "contract",
                        "integration",
                        "security",
                        "architecture",
                        "e2e",
                        "system",
                        "reliability",
                        "performance",
                        "quality",
                        "acceptance",
                        "static",
                    }
                ),
                "unit",
            )
            rows.append(
                dict(
                    file=path.relative_to(ROOT).as_posix(),
                    function=node.name,
                    level=level,
                    module="/".join(parts[:2]),
                    tc=";".join(sorted(set(own_ids))),
                    requirements=";".join(sorted(set(own_req))),
                )
            )
    for path in sorted((ROOT / "src/frontend/management-web-app/src").rglob("*.test.*")):
        content = path.read_text(encoding="utf-8")
        for match in re.finditer(r"\b(?:it|test)\(\s*['\"]([^'\"]+)", content):
            rows.append(
                dict(
                    file=path.relative_to(ROOT).as_posix(),
                    function=match[1],
                    level="frontend",
                    module="management-web-app",
                    tc="TC-UI-005" if "accessibility" in path.name else "TC-UI-001",
                    requirements="FR-15",
                )
            )
    return rows


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = fields or (list(rows[0]) if rows else ["status", "reason"])
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
