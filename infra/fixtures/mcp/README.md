# F003 MCP Gold Fixtures

This directory defines the synthetic MCP server used to validate metadata-only capability
discovery. It contains no real credential, PII or business-side effect.

## Planned Fixture Family

```text
mcp/
├── README.md
├── source-registration.json
├── gold-v1.json
├── server.py             # pinned 2025-11-25 fixture server (T040)
├── variants.py           # protocol/pagination/malformed variants (T040)
├── gold-v2.json          # schema/policy drift (T062)
└── lifecycle-scenarios.json
```

Phase 1 created the manifest and registration input. T040 added the in-process listing
server and protocol/pagination variants. T062 added v2 drift and lifecycle scenarios.

## Baseline Capabilities

Resources:

- `crm://customers/{id}`
- `docs://returns-policy`

Resource template:

- `crm://customers/{customer_id}/orders/{order_id}`

Tools:

- `search_customer`: explicit read-only candidate metadata;
- `create_return`: side-effecting;
- `delete_customer`: destructive/side-effecting;
- `ambiguous_tool`: missing safety annotation.

## Method Counters

The fixture server must count every protocol method independently. Discovery may call only
initialization and advertised listing methods. Acceptance requires zero calls for:

- `resources/read` and resource subscription;
- prompt get/expand;
- `tools/call`;
- sampling;
- elicitation;
- roots workflows.

## Variants

The fixture supports deterministic variants for incompatible protocol, multiple pages,
repeated/invalid cursor, disconnect, relevant `list_changed`, malformed capability, duplicate
identity and malicious description text. Incomplete variants never become evidence for
missing assets.

## Safety and Reproducibility

- The trusted stdio source uses an allowlisted `server_definition_ref`; registration never
  accepts an executable path or shell command.
- Tool descriptions and annotations are untrusted fixture data.
- `READ_ONLY_ALLOWED` is catalog eligibility only; the fixture must still observe zero calls.
- Expected results are maintained independently in `gold-v1.json`.
