# Documentation

| Folder / file | Content |
| --- | --- |
| [architecture/](architecture/) | `system-overview.md` (current end-to-end design), `boundaries.md` (dependency rules) |
| [adr/](adr/) | Architecture decision records |
| [runbooks/](runbooks/) | Local development, operator guide, provider onboarding, Layer 2 operations and model profiles (`config-examples/` holds profile templates) |
| [integration/](integration/) | Per-layer contract registries, checkpoints, traceability and the Layer 2 dependency graph |
| [module-status.md](module-status.md) | Human-readable status per module |
| [version-matrix.md](version-matrix.md) | Pinned runtime and tooling versions |

Module specifications live in [`../specs/`](../specs/). Dated checkpoint evidence that used to live
under `integration/*/evidence/` was removed from the working tree on 2026-11-24; links to it in the
registries and checkpoints are historical and can be read from git history (commit `aaefcdba`).
