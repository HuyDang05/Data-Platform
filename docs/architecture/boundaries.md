# Architecture boundaries

## Baseline state

The runtime is a modular monolith with three owners:

- `shared`: stable value types, contracts and observability utilities;
- `foundation`: executable configuration, health, migration, audit and smoke diagnostics;
- `layer1`: package skeleton only, status `NOT_IMPLEMENTED`.

No Layer 2 source package is present.

## Dependency rules

1. `shared` and `foundation` must not import any layer.
2. Layer domain packages must be framework-free.
3. API/workers call application use cases; infrastructure implements application ports.
4. Cross-layer communication may use only a versioned public contract.
5. Contracts must not import ORM/database implementations.
6. `bootstrap.py` composes foundation only until an approved Layer 1 module checkpoint.
7. New code follows module slices, not historical feature-number slices.
8. A DRAFT contract is not executable, published or backward-compatibility baseline.

## Layer 1 build order

For each approved module the order is:

```text
Contract → Domain → Application/Ports → Infrastructure/Adapters
         → API/Worker → Tests → Checkpoint evidence
```

The first reserved modules are source registry, connector adapters, and validation/discovery.
They have no generated spec artifacts yet; [specs/README.md](../../specs/README.md) is the
reservation ledger.

Architecture rules are executable in `scripts/check_architecture.py` and
`tests/architecture/test_boundaries.py`.
