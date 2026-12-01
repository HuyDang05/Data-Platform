# Documentation

| Folder / file | Content |
| --- | --- |
| [architecture/](architecture/) | `system-overview.md` (current end-to-end design), `boundaries.md` (dependency rules) |
| [adr/](adr/) | Architecture decision records |
| [runbooks/](runbooks/) | Local development, fresh end-to-end run, operator guide, provider onboarding, troubleshooting |
| [module-status.md](module-status.md) | Implementation and verification status per module |
| [version-matrix.md](version-matrix.md) | Pinned runtime and tooling versions, migration heads |

Versioned public contracts (JSON Schema, OpenAPI and examples) are in [`../contracts/`](../contracts/),
one folder per module.

## Which document wins

1. The code and its tests.
2. `architecture/system-overview.md`, `module-status.md` and the runbooks (current state).
3. `adr/` and the dated notes in the module READMEs: intent and history at the time of writing.
