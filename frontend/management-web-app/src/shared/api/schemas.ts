import {z} from 'zod';

/**
 * Zod schemas of the routes the new UI depends on first (health, Layer 3, catalog, lineage,
 * policy, audit, knowledge). Objects are loose so an additive backend field never breaks a
 * page; enums are kept as strings and mapped by `shared/status`. Field names follow the Python
 * projections exactly (snake_case).
 */

const nullableString = z.string().nullable();
const optionalNumber = z.number().nullable().optional();

// GET /health — foundation HealthObservation (200 healthy, 503 degraded/unhealthy).
export const healthCheckSchema = z.looseObject({
  status: z.enum(['up', 'down', 'compatible', 'incompatible', 'unknown']),
  duration_ms: z.number(),
  error_code: nullableString.optional(),
});
export const healthSchema = z.looseObject({
  schema_version: z.string(),
  status: z.enum(['healthy', 'degraded', 'unhealthy']),
  application: z.looseObject({
    name: z.string().optional(),
    version: z.string().optional(),
    source_revision: z.string(),
    built_at: z.string().nullable().optional(),
    supported_migration_heads: z.array(z.string()),
  }),
  observed_at: z.string(),
  correlation_id: z.string(),
  checks: z.looseObject({
    operational_database: healthCheckSchema,
    migration: healthCheckSchema,
    broker: healthCheckSchema,
  }),
  /** `worker_execution_checked` is always false: health never implies worker readiness. */
  scope: z.looseObject({worker_execution_checked: z.literal(false)}),
});
export type Health = z.infer<typeof healthSchema>;
export type HealthCheck = z.infer<typeof healthCheckSchema>;
export const HEALTH_CHECKS = ['operational_database', 'migration', 'broker'] as const;
/** The three fixed dependency checks of the foundation health contract (typed access). */
export function healthChecks(health: Health): Record<(typeof HEALTH_CHECKS)[number], HealthCheck> {
  return {
    operational_database: health.checks.operational_database,
    migration: health.checks.migration,
    broker: health.checks.broker,
  };
}

// GET /layer3/status
export const layer3StatusSchema = z.looseObject({
  capability: z.string(),
  queue_depth: z.number(),
  retryable_jobs: z.number(),
  integrity_failures: z.number(),
  publish_to_receipt_lag_ms: optionalNumber,
  publish_to_current_lag_ms: optionalNumber,
  store_health: z.record(z.string(), z.string()),
  safe_error_codes: z.array(z.string()).default([]),
  /** Most recent sync jobs (one per manifest version) with route counts per store; older APIs omit it. */
  jobs: z.array(z.looseObject({
    job_id: z.string(),
    scope_key: z.string(),
    manifest_id: z.string(),
    manifest_version: z.number(),
    state: z.string(),
    phase: z.string().nullable().optional(),
    planned_entry_count: z.number(),
    stores: z.array(z.looseObject({store_module: z.string(), total: z.number(), verified: z.number(), pending: z.number(), failed: z.number()})).default([]),
    created_at: z.string(),
    updated_at: z.string(),
  })).default([]),
});
export type Layer3Status = z.infer<typeof layer3StatusSchema>;
export type Layer3SyncJob = Layer3Status['jobs'][number];

export const layer3ResyncAcceptedSchema = z.looseObject({
  resync_id: z.string(),
  state: z.string(),
  safe_error_code: nullableString.optional(),
});

// GET /catalog/manifests (NEW)
export const catalogVersionSchema = z.looseObject({
  manifest_id: z.string(),
  version: z.number().nullable(),
  lifecycle: nullableString,
  completeness: nullableString,
  report_id: nullableString,
  run_id: nullableString.optional(),
  gate: nullableString,
  content_score_bp: optionalNumber,
  evaluated_at: nullableString,
  entries: optionalNumber,
  omissions: optionalNumber,
  manifest_stats: z.record(z.string(), z.number()).default({}),
});
export const layer3HeadSchema = z.looseObject({
  status: z.string(),
  manifest_id: nullableString.optional(),
  manifest_version: optionalNumber,
  manifest_checksum: nullableString.optional(),
  receipt_id: nullableString.optional(),
  safe_error_code: nullableString.optional(),
});
export const catalogScopeSchema = z.looseObject({
  scope_key: z.string(),
  root_run_id: nullableString,
  source_id: nullableString,
  source_display_name: nullableString,
  versions: z.array(catalogVersionSchema),
  head: z.looseObject({manifest_id: nullableString, revision: z.number()}).nullable(),
  current: catalogVersionSchema.nullable(),
  layer3_head: layer3HeadSchema.nullable().optional(),
});
export const catalogSchema = z.looseObject({
  items: z.array(catalogScopeSchema),
  totals: z.looseObject({
    scopes: z.number(),
    current_manifests: z.number(),
    manifest_versions: z.number(),
    entries: z.number(),
    omissions: z.number(),
  }),
  layer3: z.enum(['CONNECTED', 'FORBIDDEN', 'NOT_CONFIGURED']),
});
export type Catalog = z.infer<typeof catalogSchema>;

// POST /layer3/lineage (NEW)
export const lineageNodeSchema = z.looseObject({
  public_id: z.string(),
  kind: z.string(),
  version: z.number().nullable(),
  checksum: nullableString,
  state: nullableString,
  safe_metadata: z.record(z.string(), z.unknown()).default({}),
  catalogued: z.boolean(),
});
export const lineageEdgeSchema = z.looseObject({
  edge_id: z.string(),
  kind: z.string(),
  from_id: z.string(),
  to_id: z.string(),
  checksum: z.string(),
  state: z.string(),
  required: z.boolean(),
  missing_reason: nullableString.optional(),
});
export const lineageTraceSchema = z.looseObject({
  status: z.string(),
  completeness: z.enum(['COMPLETE', 'PARTIAL', 'MISSING']),
  anchor_id: z.string(),
  direction: z.string(),
  nodes: z.array(lineageNodeSchema),
  edges: z.array(lineageEdgeSchema),
  missing_links: z.array(z.string()),
  next_cursor: nullableString,
  truncated_node_ids: z.array(z.string()),
  budget: z.looseObject({
    hops: z.number(),
    calls: z.number(),
    max_calls: z.number(),
    max_nodes: z.number(),
    exhausted: z.boolean(),
  }),
});
export type LineageTrace = z.infer<typeof lineageTraceSchema>;

export interface LineageTraceRequest {
  anchor_kind: 'MANIFEST' | 'ARTIFACT' | 'ENTITY' | 'CHUNK' | 'CLAIM' | 'CATALOG_OBJECT' | 'SOURCE_REFERENCE';
  /** Typed node id: `m08-manifest:<id>@<v>`, `l2-artifact:<id>@<v>`, `source:<id>`, `evidence:<id>`. */
  anchor_id: string;
  direction?: 'UPSTREAM' | 'DOWNSTREAM' | 'BOTH';
  depth?: number;
  limit?: number;
  max_nodes?: number;
  cursor?: string | null;
  scope_key?: string | null;
}

// GET /governance/access-policies (NEW)
export const accessPolicySchema = z.looseObject({
  policy_id: z.string(),
  revision: z.number(),
  checksum: z.string(),
  organization_id: z.string(),
  effective_from: z.string(),
  effective_until: z.string(),
  active: z.boolean(),
  revoked_at: nullableString.optional(),
  source_kind: z.string(),
  purposes: z.array(z.string()),
  grants: z.looseObject({
    scopes: z.array(z.string()),
    modes: z.array(z.string()),
    classifications: z.array(z.string()),
    historical_access: z.boolean(),
  }),
  obligations: z.array(z.looseObject({
    obligation_id: z.string(),
    kind: z.string(),
    method_ref: nullableString.optional(),
    required: z.boolean(),
  })),
  state: z.string(),
  enforcement_point: z.string(),
});
export const accessPoliciesSchema = z.looseObject({
  source: z.looseObject({
    kind: z.string(),
    file: nullableString,
    file_revision: z.number(),
    file_checksum: z.string(),
    enforcement_point: z.string(),
  }),
  items: z.array(accessPolicySchema),
  store_access: z.looseObject({
    store_purpose: nullableString,
    role_mappings: z.record(z.string(), z.looseObject({
      curated: z.array(z.string()),
      vector: z.array(z.string()),
      graph: z.array(z.string()),
      pii: z.boolean(),
    })),
  }),
  knowledge_principal: z.looseObject({organization_id: nullableString, roles: z.array(z.string())}),
  observed_at: z.string(),
});
export type AccessPolicies = z.infer<typeof accessPoliciesSchema>;

// GET /audit (EXTENDED)
export const auditEventSchema = z.looseObject({
  audit_id: z.string(),
  layer: z.enum(['L1', 'L2', 'L4']),
  module: nullableString.optional(),
  actor: nullableString.optional(),
  action: z.string(),
  resource: nullableString.optional(),
  resource_kind: nullableString.optional(),
  timestamp: z.string(),
  correlation_id: nullableString.optional(),
  request_id: nullableString.optional(),
  outcome: nullableString.optional(),
  reason: nullableString.optional(),
  metadata: z.record(z.string(), z.unknown()).optional(),
});
export const auditPageSchema = z.looseObject({
  items: z.array(auditEventSchema),
  next_cursor: nullableString,
  sources: z.record(z.string(), z.string()),
});
export type AuditPage = z.infer<typeof auditPageSchema>;

// GET /knowledge/capabilities (NEW) and POST /knowledge/query (NEW)
export const knowledgeCapabilitiesSchema = z.looseObject({
  runtime_enabled: z.boolean(),
  snapshot: z.looseObject({
    observed_at: z.string(),
    capabilities: z.record(z.string(), z.looseObject({})),
  }),
  principal: z.looseObject({
    principal_id: z.string(),
    organization_id: z.string(),
    roles: z.array(z.string()),
  }),
});
/** GovernedKnowledgeResponseV1 — validated server side; kept loose here. */
export const knowledgeResponseSchema = z.looseObject({status: z.string()});
