import {apiGet, apiRequest} from './http';
import {routes} from './routes';
import {
  accessPoliciesSchema,
  auditPageSchema,
  catalogSchema,
  healthSchema,
  knowledgeCapabilitiesSchema,
  knowledgeResponseSchema,
  layer3ResyncAcceptedSchema,
  layer3StatusSchema,
  lineageTraceSchema,
  type LineageTraceRequest,
} from './schemas';
import {COMMAND_ROLES} from './session';

/** GET /health; a 503 still carries the observation (degraded / unhealthy). */
export function getHealth(signal?: AbortSignal) {
  return apiGet(routes.health, {schema: healthSchema, acceptStatuses: [503], anonymous: true, signal});
}

export function getLayer3Status(signal?: AbortSignal) {
  return apiGet(routes.layer3Status, {schema: layer3StatusSchema, signal});
}

export function requestLayer3Resync(body: {
  mode: 'VERIFY_ONLY' | 'REPAIR' | 'REBUILD_TEST';
  reason_code: string;
  scope_key?: string;
  manifest_id?: string;
}) {
  return apiRequest(routes.layer3Resync, {
    method: 'POST',
    body,
    schema: layer3ResyncAcceptedSchema,
    roles: COMMAND_ROLES.layer3Resync,
    idempotent: true,
  });
}

export function getCatalogManifests(signal?: AbortSignal) {
  return apiGet(routes.catalogManifests, {schema: catalogSchema, signal});
}

export async function traceLineage(body: LineageTraceRequest, signal?: AbortSignal) {
  return (await apiRequest(routes.layer3Lineage, {method: 'POST', body, schema: lineageTraceSchema, signal})).data;
}

export function getAccessPolicies(signal?: AbortSignal) {
  return apiGet(routes.accessPolicies, {schema: accessPoliciesSchema, signal});
}

export interface AuditFilters {
  correlation_id?: string;
  layer?: readonly ('L1' | 'L2' | 'L4')[];
  resource?: string;
  since?: string;
  cursor?: string | null;
  page_size?: number;
}

export function getAudit(filters: AuditFilters = {}, signal?: AbortSignal) {
  return apiGet(routes.audit, {
    schema: auditPageSchema,
    query: {
      correlation_id: filters.correlation_id,
      layer: filters.layer,
      resource: filters.resource,
      since: filters.since,
      cursor: filters.cursor,
      page_size: filters.page_size,
    },
    signal,
  });
}

export function getKnowledgeCapabilities(signal?: AbortSignal) {
  return apiGet(routes.knowledgeCapabilities, {schema: knowledgeCapabilitiesSchema, signal});
}

/** POST /knowledge/query with a KnowledgeQueryV1 body (request_id/deadline set by caller). */
export function runKnowledgeQuery(body: Record<string, unknown>, signal?: AbortSignal) {
  return apiRequest(routes.knowledgeQuery, {method: 'POST', body, schema: knowledgeResponseSchema, signal});
}
