# Implementation Plan: L5-M02 — Management Web Application

**Branch**: `main` | **Date**: 2026-10-15 | **Spec**: [spec.md](spec.md)

## Summary

Create an isolated React single-page application in `frontend/management-web-app` and consume the
versioned L5-M01 OpenAPI contract through generated types plus a typed fetch client. The Vite
development proxy and production same-origin `/api/management/v1` boundary are the only browser
network path. The legacy console remains frozen and becomes a documented rollback target.

## Constitution check

- [x] One owning module and no feature-first package
- [x] Versioned contract precedes implementation
- [x] UI domain/view models remain independent of backend internals
- [x] Cross-module access uses the L5-M01 public OpenAPI contract only
- [x] L5-M02 owns no database or migration
- [x] Browser persistence excludes secrets and mutations remain server-authoritative
- [x] Contract, accessibility, browser and build evidence gates are defined

Post-design review: PASS. No constitution exception or ADR is required.

## Technical context

**Runtime/dependencies**: Node.js 23.7.0; npm 10.9.2; React 19.3.1; TypeScript 5.9.3 strict;
Vite 7.1.12; React Router 7.14.0; TanStack Query 5.104.2; React Hook Form 7.90.0; Zod 4.6.5;
Ant Design 6.6.5; `@ant-design/icons`; openapi-typescript 7.13.0; openapi-fetch 0.17.0;
Vitest 3.2.4; Playwright 1.64.1
**Storage/migration namespace**: none; in-memory query cache only, no browser secret persistence
**External systems**: same-origin L5-M01 HTTP API; Vite proxy to local FastAPI during development
**Performance budgets**: route content remains usable at 360px and 1280px; catalog filters all 15
items client-side; background refresh is labelled stale and never blocks retained content
**Compatibility strategy**: additive refinement of the DRAFT L5-M01 response schemas; generated
output is checked for drift; legacy UI remains frozen until later parity approval

## Concrete structure

```text
frontend/
├── management-console/              # legacy, frozen rollback target
└── management-web-app/
    ├── src/{api,app,components,features,styles,test}/
    ├── e2e/
    └── scripts/
specs/005-l5-m02-management-web-app/
integration/layer5/evidence/
```

## Design approach

- App shell owns navigation presentation; route definitions explicitly mark enabled destinations.
- Feature folders own Dashboard and Connectors views, schemas and tests.
- `openapi-typescript` generates path/component types; `openapi-fetch` performs all API calls.
- Zod validates untrusted runtime payloads before view mapping; generated types are not rewritten.
- TanStack Query owns request, stale, error and invalidation behavior. This increment has no mutation.
- Ant Design receives custom semantic tokens; a small CSS layer handles layout and responsive shell.
- E2E starts a real FastAPI gateway preview plus Vite, records request methods/paths and captures
  desktop/narrow screenshots.

## Design artifacts

- `research.md`: versions, generated-client, routing, test and rollback decisions
- `data-model.md`: browser view entities and state rules
- `contracts/ui-route-contract.md`: route/navigation and API-consumption contract
- `quickstart.md`: runnable local and verification workflow
- `tasks.md`: dependency-ordered implementation
- `traceability.md`: requirements to code/tests/evidence

## Delivery sequence

Contract → UI domain/view models → API adapter → application shell/pages → tests → evidence

## Risks and rollback

The largest risk is mismatch between the current underspecified OpenAPI responses and real gateway
JSON. The contract is refined additively before generation and protected by drift tests. Activation
changes the selected static root only after build and browser gates pass. Rollback selects
`frontend/management-console` again; no database, connector or Layer 1 state is changed. The two
frontends are never mounted at the same production root.

## 2026-10-22 generated-client delta

The generated API boundary now represents MongoDB and Google Drive create payloads as a
`connector_key` discriminated union. The existing source wizard deliberately narrows its submission
to MongoDB because the Drive runtime is not production `AVAILABLE`. Google Drive must not appear as
a selectable creation path until backend catalog/action policy is promoted with live evidence.

## 2026-10-23 development Google Drive wizard delta

The wizard renders Google Drive only when the backend catalog explicitly returns it as `AVAILABLE`
with `CREATE_SOURCE`; default production composition remains fail-closed. Development/test
activation supports one-time Service Account paste/upload, reviewed Drive scope, masked review and
DRAFT/NOT_RUN completion. Refresh never starts a run; Validate and Discover are separate commands.
Component and browser journeys cover this path without promoting live-provider evidence.
