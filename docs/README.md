# Documentation

| Folder / file | Content |
| --- | --- |
| [architecture/](architecture/) | `system-overview.md` (current end-to-end design), `boundaries.md` (dependency rules) |
| [adr/](adr/) | Architecture decision records |
| [runbooks/](runbooks/) | Local development, operator guide, provider onboarding, Layer 2 operations and model profiles (`config-examples/` holds profile templates) |
| [integration/](integration/) | Per-layer contract registries, checkpoints, traceability and the Layer 2 dependency graph |
| [module-status.md](module-status.md) | Human-readable status per module |
| [design/layer5/](design/layer5/) | Control Plane design spec (`README.md`), screen ↔ API mapping and deviations (`INTEGRATION.md`), screen prototypes |
| [version-matrix.md](version-matrix.md) | Pinned runtime and tooling versions |

Module specifications live in [`../specs/`](../specs/). Dated checkpoint evidence that used to live
under `integration/*/evidence/` was removed from the working tree on 2026-11-24; links to it in the
registries and checkpoints are historical and can be read from git history (commit `aaefcdba`).

## Which document wins

1. The code and its tests.
2. `architecture/system-overview.md`, `module-status.md`, the runbooks, `design/layer5/INTEGRATION.md`
   (current state).
3. `integration/` registries and checkpoint tables: the **formal** status recorded on the date shown;
   a `BLOCKED` or `DRAFT` checkpoint does not mean the code is absent.
4. `../specs/`, `adr/`, `design/layer5/README.md` and the module READMEs' dated "as-built" notes:
   intent and history at the time of writing.
