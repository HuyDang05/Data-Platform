# L5-M01 Wave A gateway evidence — 2026-10-16

Typed source create/list/detail and validate/discover/run polling routes are present in the OpenAPI
contract. The local profile persists only sanitized source/run projections to
`artifacts/l5m02-wave-a-preview.json`; it rejects raw secret keys and masks credential references.
Focused Layer 5 and Wave A tests passed. Production M01/M03 SQL/worker facades are still pending, so
the canonical policy prevents mutation while connectors are BETA.

Rollback: stop the React preview, remove the local artifact, and use the legacy console command in
`docs/runbooks/local-development.md`. The legacy PostgreSQL demo was not removed or modified.

