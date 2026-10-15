# L5-M02 Route and Consumption Contract

| Route | Navigation | Data read | Actions |
| --- | --- | --- | --- |
| `/dashboard` | enabled | `GET /api/management/v1/dashboard` | refresh read |
| `/connectors` | enabled | `GET /api/management/v1/connectors` | filters, open detail |
| `/connectors/:connectorKey` | deep link | `GET /api/management/v1/connectors/{connector_key}` | create only if allowed |
| `/` | redirect | none | redirect to dashboard |
| unknown | not found | none | return to dashboard/catalog |

Sources, Assets, Operations/Runs, Approvals, Audit and Settings are rendered as disabled IA items
without an `href`, router navigation or keyboard action.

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
