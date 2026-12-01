# L5-M02 Route and Consumption Contract

| Route | Navigation | Data read | Actions |
| --- | --- | --- | --- |
| `/dashboard` | enabled | `GET /api/management/v1/dashboard` | refresh read |
| `/connectors` | enabled | `GET /api/management/v1/connectors` | filters, open detail |
| `/connectors/:connectorKey` | deep link | `GET /api/management/v1/connectors/{connector_key}` | create only if allowed |
| `/` | redirect | none | redirect to dashboard |
| unknown | not found | none | return to dashboard/catalog |

The Sources list is enabled. Source creation/detail, Assets, Operations/Runs, Approvals, Audit and
Settings are rendered as disabled IA items without an `href`, router navigation or keyboard
action in the canonical production composition.

## Network policy

- Allowed browser origin path prefix: `/api/management/v1/`.
- Allowed methods in this increment: `GET` only.
- No provider hostname, demo endpoint or owner-module endpoint is accepted.
- Page initialization and refresh never invoke validation, discovery, approval or publication.

## Generation contract

`src/api/generated/schema.ts` is generated from
`specs/004-l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml`. The committed
file must equal fresh generator output. Runtime parsing is an additional trust-boundary check and
does not replace generated response types.

## Operational routes (2026-10-16)

| Route | Query/action behavior |
| --- | --- |
| `/assets`, `/assets/:id` | Read asset hierarchy/model/evidence only |
| `/operations/runs`, `/operations/runs/:id` | Read durable run state; polling only while non-terminal |
| `/approvals`, `/approvals/:id` | Explicit HITL/decision/publish mutations with actor and reason |
| `/audit` | Read browser-safe audit projection only |

These routes are reserved and their page implementations remain available for the preview manager,
but the 2026-10-20 canonical runtime does not compose the required M03 projection. Production
navigation therefore keeps them disabled; direct deep links render a no-request unavailable state.
The gateway returns Problem Details `503 MANAGEMENT_DEPENDENCY_UNAVAILABLE` if a client calls an
uncomposed capability. `/settings` remains disabled. A navigation item is enabled only when its
page has a real production gateway query and honest loading, empty and error states.
