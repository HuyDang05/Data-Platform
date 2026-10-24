# Architecture boundaries

## Current transition state

The runtime is a modular monolith with three owners:

- `shared`: stable value types, contracts and observability utilities;
- `foundation`: executable configuration, health, migration, audit and smoke diagnostics;
- `layer1`: implemented module slices with capability-gated production composition; provider
  execution remains unavailable and CP03-v2 is NOT PASS;
- `layer5`: browser-safe management gateway plus React/Vite development application; no production
  frontend cutover has been approved.

No Layer 2 source package is present.

## Dependency rules

1. `shared` and `foundation` must not import any layer.
2. Layer domain packages must be framework-free.
3. API/workers call application use cases; infrastructure implements application ports.
4. Cross-layer communication may use only a versioned public contract.
5. Contracts must not import ORM/database implementations.
6. `bootstrap.py` may compose guarded Layer 1 read/run plumbing, but provider execution and frontend
   cutover remain fail-closed until approved Layer 1 checkpoints.
7. New code follows module slices, not historical feature-number slices.
8. A DRAFT contract is not executable, published or backward-compatibility baseline.

## Layer 1 build order

For each approved module the order is:

```text
Contract → Domain → Application/Ports → Infrastructure/Adapters
         → API/Worker → Tests → Checkpoint evidence
```

The canonical modules are source registry, connector adapters, validation/discovery, management
gateway and management web application. Their generated artifacts and status are indexed by
[specs/README.md](../../specs/README.md).

Architecture rules are executable in `scripts/check_architecture.py` and
`tests/architecture/test_boundaries.py`.

## Layer 1 management release boundary

The browser talks only to the L5 management gateway. L5 owns browser-safe composition and
redaction; it does not call provider SDKs or persist Layer 1 state. Layer 1 owns connector runtime
selection, metadata-only provider calls, durable runs/candidates/reviews/manifests/references and
their organization scope. Layer 2 receives only an expiring read reference and eligible asset
metadata after explicit publication. GET, refresh and polling paths are read-only. MongoDB document
reads and Google Drive content/download/export calls are outside this boundary.
