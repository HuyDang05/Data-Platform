"""Acyclic supersession and active-head validation."""


def validate_supersession(edges: dict[str, tuple[str, ...]], active_heads: set[str]) -> None:
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(node: str) -> None:
        if node in visiting:
            raise ValueError("supersession cycle")
        if node in visited:
            return
        visiting.add(node)
        for successor in edges.get(node, ()):
            visit(successor)
        visiting.remove(node)
        visited.add(node)

    for node in edges:
        visit(node)
    descendants = {item for values in edges.values() for item in values}
    roots = (set(edges) | descendants) - set(edges)
    if active_heads != roots:
        raise ValueError("active heads do not match terminal snapshots")


__all__ = ["validate_supersession"]
