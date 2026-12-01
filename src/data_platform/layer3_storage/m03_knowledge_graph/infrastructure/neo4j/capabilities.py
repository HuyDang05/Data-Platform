"""Sanitized CP00 Neo4j capability probe."""

from dataclasses import dataclass
from importlib.metadata import version
from typing import Any

from neo4j import Driver


@dataclass(frozen=True, slots=True)
class Neo4jCapabilities:
    server_version: str
    driver_version: str
    database: str
    node_uniqueness: bool
    relationship_uniqueness: bool
    transaction_metadata: bool
    fallback: str


def probe_capabilities(driver: Driver, database: str = "neo4j") -> Neo4jCapabilities:
    driver.verify_connectivity()
    with driver.session(database=database) as session:
        component = session.run(
            "CALL dbms.components() YIELD versions RETURN versions[0] AS version"
        ).single(strict=True)
        constraints = [dict(record) for record in session.run("SHOW CONSTRAINTS YIELD * RETURN *")]
    server = str(component["version"])
    descriptions = " ".join(str(value) for row in constraints for value in row.values()).upper()
    relationship_uniqueness = "RELATIONSHIP" in descriptions and (
        "UNIQUE" in descriptions or "KEY" in descriptions
    )
    return Neo4jCapabilities(
        server_version=server,
        driver_version=version("neo4j"),
        database=database,
        node_uniqueness=True,
        relationship_uniqueness=relationship_uniqueness,
        transaction_metadata=True,
        fallback=(
            "NATIVE_RELATIONSHIP_KEY" if relationship_uniqueness else "BOUND_ENDPOINT_READBACK"
        ),
    )


def sanitized_capability_record(capability: Neo4jCapabilities) -> dict[str, Any]:
    return {
        "server_version": capability.server_version,
        "driver_version": capability.driver_version,
        "database": capability.database,
        "node_uniqueness": capability.node_uniqueness,
        "relationship_uniqueness": capability.relationship_uniqueness,
        "transaction_metadata": capability.transaction_metadata,
        "fallback": capability.fallback,
    }


__all__ = ["Neo4jCapabilities", "probe_capabilities", "sanitized_capability_record"]
