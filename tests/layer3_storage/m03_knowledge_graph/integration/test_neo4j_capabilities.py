import os

import pytest
from neo4j import GraphDatabase

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.capabilities import (
    probe_capabilities,
)


@pytest.mark.integration
def test_real_neo4j_capabilities_when_approved_target_is_supplied() -> None:
    uri = os.getenv("L3_M03_TEST_NEO4J_URI")
    username = os.getenv("L3_M03_TEST_NEO4J_USERNAME")
    password = os.getenv("L3_M03_TEST_NEO4J_PASSWORD")
    if not all((uri, username, password)):
        pytest.skip("BLOCKED: approved disposable Neo4j target was not supplied")
    with GraphDatabase.driver(uri, auth=(username, password)) as driver:
        capability = probe_capabilities(driver)
    assert capability.node_uniqueness
    assert capability.fallback in {"NATIVE_RELATIONSHIP_KEY", "BOUND_ENDPOINT_READBACK"}
