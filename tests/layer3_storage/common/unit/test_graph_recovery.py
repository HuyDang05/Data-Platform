"""A graph that was down at start-up is re-probed and published to the read path + status."""

from __future__ import annotations

from data_platform.layer3_storage.m03_knowledge_graph.composition import (
    KnowledgeGraphComposition,
)
from data_platform.layer3_storage.wiring.composition import Layer3Composition
from data_platform.layer3_storage.wiring.runtime import Layer3Runtime
from data_platform.layer4_access.m01_unified_access.infrastructure.readiness import (
    ReadinessRecord,
    StaticReadinessRegistry,
)
from data_platform.layer4_access.wiring.retrieval import Layer4RetrieverRegistry


def _runtime(retry: object) -> Layer3Runtime:
    runtime = Layer3Runtime(Layer3Composition("NOT_CONFIGURED", graph_status="GRAPH_UNAVAILABLE"))
    runtime.stores["L3-M03"] = "GRAPH_UNAVAILABLE"
    runtime.store_health["L3-M03"] = "DOWN"
    runtime.graph_retry = retry  # type: ignore[assignment]
    return runtime


def test_recover_graph_keeps_waiting_while_the_probe_fails() -> None:
    runtime = _runtime(lambda: None)

    assert runtime.recover_graph() is None
    assert runtime.stores["L3-M03"] == "GRAPH_UNAVAILABLE"
    assert runtime.store_health["L3-M03"] == "DOWN"
    assert runtime.graph_retry is not None


def test_recover_graph_publishes_status_and_composition_once_available() -> None:
    graph = KnowledgeGraphComposition("AVAILABLE")
    runtime = _runtime(lambda: graph)

    assert runtime.recover_graph() is graph
    assert runtime.composition.graph_status == "AVAILABLE"
    assert runtime.composition.knowledge_graph is graph
    assert runtime.stores["L3-M03"] == "AVAILABLE"
    assert runtime.store_health["L3-M03"] == "UP"
    assert runtime.graph_retry is None
    assert runtime.recover_graph() is None  # nothing left to retry


def test_layer4_registries_accept_a_late_graph() -> None:
    registry = Layer4RetrieverRegistry(None, None)
    readiness = StaticReadinessRegistry({"graph": ReadinessRecord(False)})
    branch = object()

    registry.register_graph(branch)  # type: ignore[arg-type]
    readiness.update("graph", ReadinessRecord(True, "1.0", "cp"))

    assert registry.for_modality("GRAPH") is branch
    assert readiness.dependency_ready("graph")
    assert readiness.contract_version("graph") == "1.0"
    assert readiness.accepted_checkpoint("graph") == "cp"
