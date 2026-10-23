# Module Specification: L5-M02 — Management Web Application

**Status**: APPROVED FOR IMPLEMENTATION
**Owner**: Layer 5 / L5-M02
**Boundary**: Browser management experience consuming L5-M01 only
**Date**: 2026-10-15

## Purpose and outcomes

L5-M02 gives platform operators a clear Vietnamese management experience for understanding
platform health, browsing the governed connector catalog, and inspecting connector availability.
It replaces the active static console without deleting it, and never invents readiness, performs
provider work, or exposes a source-creation path that the backend has not allowed.

## User scenarios and testing

### US-01 — Understand platform state (Priority P1)

An operator opens the dashboard and can distinguish connector availability, source lifecycle,
run status, asset eligibility, pending approvals, platform health and recent activity using the
current management service response. Missing capabilities are shown as unavailable, not as zero or
sample data.

**Acceptance scenarios**

1. **Given** the management service responds, **when** the dashboard loads, **then** its summary is
   rendered with a visible freshness indicator and no source registry, discovery tree or publish
   workflow embedded in the page.
2. **Given** a summary field is unavailable, **when** the dashboard renders, **then** the user sees
   an explicit unavailable state rather than a fabricated count.
3. **Given** the request is pending, stale, empty or failed, **when** state changes, **then** the page
   exposes a distinguishable loading, stale, empty or recoverable error state.

### US-02 — Browse the connector catalog (Priority P1)

An operator browses exactly 15 canonical connectors and narrows them by native category, project
scope, accepted data kind, runtime status and provider.

**Acceptance scenarios**

1. **Given** the canonical catalog response, **when** the page loads, **then** exactly 15 connector
   cards are shown and each identifies scope, status, native capabilities and accepted data kinds.
2. **Given** one or more filters, **when** the operator changes them, **then** only matching cards
   remain and a no-results state explains how to clear the filters.
3. **Given** a catalog-only or non-actionable connector, **when** its card is shown, **then** detail
   remains available but source creation is unavailable and the backend-provided reason is visible.

### US-03 — Inspect connector details safely (Priority P1)

An operator opens a stable deep link for a connector and reviews its description, provider, scope,
runtime status, native capabilities, accepted kinds, configuration schema version, availability,
allowed actions, disabled reason and documentation/help.

**Acceptance scenarios**

1. **Given** a known connector, **when** its detail route loads, **then** all server-provided fields
   are represented truthfully and the breadcrumb permits return to the catalog.
2. **Given** the backend does not allow source creation, **when** detail renders, **then** no enabled
   creation action or alternate wizard path is available.
3. **Given** an unknown connector or request failure, **when** detail loads, **then** a safe,
   understandable error with retry/back navigation is shown.

### US-04 — Navigate an honest application shell (Priority P2)

An operator uses a consistent shell with sidebar, top bar, breadcrumb, global status, user/role,
page header and notification/error region. Dashboard and Connectors are enabled. Sources, Assets,
Operations/Runs, Approvals, Audit and Settings are visibly planned but non-interactive until they
have real content.

**Acceptance scenarios**

1. **Given** keyboard-only input, **when** navigating enabled controls, **then** order and focus are
   visible and every action has an accessible name.
2. **Given** a narrow viewport, **when** the shell is used, **then** navigation and page content
   remain readable without hiding enabled functions.
3. **Given** a planned destination, **when** shown in navigation, **then** it cannot be invoked and
   is labelled as not yet available.

### US-05 — Configure MongoDB Atlas entirely in the product (Priority P1)

A professional operator selects MongoDB, enters source identity, Atlas SRV host, database and
collection scope, then supplies username/password once through the six-step wizard. The browser
submits the credential only to L5-M01, never persists it, and never receives it back. The backend
returns a masked credential receipt/reference. The operator can explicitly validate and discover,
follow the durable run after refresh, and inspect discovered databases, collections, declared
validators and indexes.

**Acceptance scenarios**

1. **Given** MongoDB is available, **when** the wizard opens, **then** it accepts a credential-free
   SRV host, target database and optional collection include/exclude scope.
2. **Given** valid credentials, **when** create completes, **then** the response contains only a
   credential reference and the password is absent from browser storage, logs and projections.
3. **Given** a source, **when** the operator explicitly requests validate or discover, **then** the
   command returns 202 plus a durable run location and refresh resumes polling without rerunning it.
4. **Given** invalid credentials, DNS/TLS failure or timeout, **when** a run finishes, **then** a
   safe normalized error is shown without echoing URI, username or password.
5. **Given** discovery succeeds, **then** only metadata is returned; documents are never read or
   sent to the browser.
6. **Given** the operator has entered values in any wizard step, **when** they move forward or back
   while the wizard remains open, **then** every value is restored and the final create command uses
   the complete reviewed form; the credential still MUST NOT be written to browser persistence.

### Edge cases

- The gateway returns malformed or incomplete payloads; the UI reports a contract/data error.
- The gateway returns Problem Details with or without a correlation identifier.
- A catalog filter matches no connector or the catalog is legitimately empty.
- A connector has no accepted kind, documentation URL or allowed action.
- A request succeeds and later becomes stale or fails during refresh; retained data is labelled stale.
- Direct navigation targets an unknown connector key.

## Scope

### In scope

- A production-ready application shell and design language with Vietnamese labels.
- Dashboard, connector catalog and connector detail backed exclusively by L5-M01.
- Honest navigation for the target information architecture.
- Generated management-contract consumption, normalized errors and query lifecycle behavior.
- Automated checks for contract drift, behavior, accessibility and browser journeys.
- An explicit legacy/deprecation boundary and reversible activation procedure.

### Out of scope

- Source creation wizard, source registry, assets, runs, approvals, audit and settings pages.
- Connector/provider implementation, discovery, eligibility, publication or other Layer 1 logic.
- Authentication redesign, performance optimization or production environment hardening.
- Direct browser communication with a provider or owner-module API.
- Deleting the legacy management console.

## Functional requirements

- **WEB-FR-001**: The product MUST expose one consistent shell containing sidebar, top bar,
  breadcrumb, global status, user/role context, page header and notification/error region.
- **WEB-FR-002**: Only Dashboard, Connector Catalog and Connector Detail MUST be actionable routes;
  planned destinations MUST be truthful, labelled and non-interactive.
- **WEB-FR-003**: The dashboard MUST render connector totals/status, source lifecycle, run state,
  asset eligibility, pending approvals, platform health and recent activity from L5-M01, preserving
  unavailable semantics instead of replacing them with sample or zero values.
- **WEB-FR-004**: The catalog MUST render exactly the 15 canonical connector definitions returned
  by L5-M01 and support filters for category, scope, accepted kind, runtime status and provider.
- **WEB-FR-005**: Every connector card MUST distinguish thesis-core/catalog-only, runtime status,
  native capabilities, accepted kinds, actionability and disabled reason.
- **WEB-FR-006**: Connector detail MUST show description, provider, scope, runtime status, native
  capabilities, accepted kinds, configuration schema version, availability, allowed actions,
  disabled reason and documentation/help using server authority.
- **WEB-FR-007**: A create-connection action MUST be visible/enabled only when the backend explicitly
  allows it; catalog-only connectors MUST have no alternate route into creation.
- **WEB-FR-008**: Loading, empty, stale and error states MUST be visually and semantically distinct;
  service problems MUST be translated into concise Vietnamese messages while retaining safe
  correlation evidence.
- **WEB-FR-009**: Loading or refreshing a page MUST NOT start discovery or any provider operation.
- **WEB-FR-010**: Browser requests MUST target only the same-origin L5-M01 management boundary;
  secrets MUST NOT be stored in browser persistence.
- **WEB-FR-011**: Typography, spacing, colors, tables, badges, statuses and feedback states MUST be
  consistent, responsive, keyboard operable, visibly focused and contrast appropriate.
- **WEB-FR-012**: Icons MUST come from one coherent icon family; improvised text glyphs MUST NOT be
  used as interface icons.
- **WEB-FR-013**: User-facing labels MUST be clear Vietnamese; important technical terms MAY retain
  their English name (English) when useful.
- **WEB-FR-014**: The browser contract consumer MUST be reproducibly generated from the canonical
  management contract and fail verification when generated output drifts.
- **WEB-FR-015**: The existing static console MUST remain recoverable, be explicitly deprecated,
  and never be served concurrently as an ambiguous production root.

## Key entities

- **Dashboard Summary**: freshness plus connector, source, run, asset, approval, health and activity
  projections, each capable of representing unavailable data.
- **Connector Definition**: stable key, name, description, provider, category, project scope,
  runtime status, native capabilities, accepted kinds, schema version, availability, allowed
  actions, disabled reason and documentation/help.
- **Navigation Destination**: label, route, availability and reason when disabled.
- **Problem Detail**: safe title, detail, status, code and optional correlation identifier.

## Dependencies and assumptions

- L5-M01 remains the sole browser-safe authority and returns the canonical 15-item catalog.
- Backend `allowed_actions` and `disabled_reason` are authoritative; the UI does not infer permission.
- Unimplemented dashboard projections may be returned as unavailable and must stay visibly honest.
- The current operator identity/role is display context supplied by the application boundary; this
  increment does not redesign authentication.
- The legacy static console is retained only for rollback and is not extended.

## Success criteria

- **WEB-SC-001**: A new operator can reach dashboard, catalog and any connector detail using visible
  navigation and breadcrumbs without encountering a dead actionable control.
- **WEB-SC-002**: The catalog journey consistently shows all 15 canonical connectors, and all nine
  catalog-only entries have no enabled creation path.
- **WEB-SC-003**: Automated network evidence shows page load and refresh issue read-only management
  requests only and initiate zero discovery/provider calls.
- **WEB-SC-004**: Loading, empty, stale and error conditions are independently demonstrable for the
  dashboard and catalog.
- **WEB-SC-005**: Keyboard and automated accessibility smoke checks report no serious or critical
  violations on dashboard, catalog and connector detail at desktop and narrow viewport sizes.
- **WEB-SC-006**: Contract generation/drift, static analysis, unit/component, browser journey and
  production build gates all pass from documented local commands.
- **WEB-SC-007**: A reviewer can restore the legacy console using the documented rollback without
  deleting source or changing Layer 1 data.

## Acceptance checkpoints

1. Contract: canonical L5-M01 input and generated consumer output are reproducible and drift-checked.
2. Experience: shell, dashboard, catalog and detail meet the scenarios without hidden fake actions.
3. Safety: only L5-M01 reads occur; no provider call, automatic discovery or browser secret storage.
4. Verification: type, lint, unit, component, accessibility, browser and production-build evidence pass.
5. Rollback: legacy files remain intact and only one production frontend root is documented/selected.

## Clarifications

No blocking clarification remains.
# Wave A source-management UI delta (2026-10-16)

The application owns `/sources`, `/sources/new` and `/sources/:id`. The list supports search,
lifecycle filtering, sortable columns and loading/empty/error states. The wizard has six explicit
steps (connector, identity, credential reference/authorization, discovery scope, masked review and
receipt) and lists only thesis-core `AVAILABLE` connectors allowed by the backend. Detail presents
overview, configuration versions, validation, discovery, data model/assets, publication and audit;
validate/discover are user-triggered and polling stops on terminal state. Refresh reuses the durable
run/source identifiers and never starts provider work.

MongoDB is now `AVAILABLE` from executable adapter and contract evidence, so the wizard enables its
Atlas path. S3 and Google Drive remain locked until their own adapters and evidence are composed.
Live acceptance against a user-owned Atlas project remains an environment-specific checkpoint.

## Operational review UI delta (2026-10-16)

- `/assets` and `/assets/:id` present provider-neutral NoSQL/file hierarchy, technical metadata,
  fact origin, eligibility and evidence without source payload content.
- `/operations/runs` and `/operations/runs/:id` read durable backend run progress, step history,
  timestamps and correlation identifiers; page load never starts a command.
- `/approvals` and `/approvals/:id` keep candidates distinct from manifests. HITL review is offered
  only for `NEEDS_REVIEW`; approve/reject/request-changes and publish remain backend-authoritative.
- `/audit` renders the safe actor/action/resource/time/correlation/outcome/reason projection.
- Publication success shows the receipt, manifest version and Layer 2 delivery state. UI state is not
  accepted as proof of publication.

Acceptance remains partial until production M03 composition replaces the local persistent preview,
Wave A has executable provider evidence, and both full browser mutation journeys pass.

## Connector-aware data model and assets delta (2026-10-23)

- Source detail reads persisted backend assets and never starts discovery on load or refresh.
- Google Drive renders a `drive/root -> folder -> file` tree with explicit node kinds and filters
  for MIME, eligibility, folder, review state and name. MongoDB renders
  `database -> collection -> index` with technical metadata and no document/sample content.
- Asset detail shows metadata, provenance, eligibility reason, policy version, candidate checksum
  and change classification. Layer 1 exposes no content preview.
- Loading, empty, error and unavailable states are explicit, and allowed actions remain
  server-authoritative.
- Desktop and narrow browser evidence covers create, validate, discover, tree display, mixed
  eligibility states, refresh persistence and absence of browser provider/content requests.

This UI delta is ready for review but does not constitute publication completion.
