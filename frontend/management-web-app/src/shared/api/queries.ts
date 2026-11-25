import {z} from 'zod';
import {getAudit, getCatalogManifests, getHealth, getKnowledgeCapabilities, getLayer3Status} from './controlPlane';
import {apiGet} from './http';
import {POLL, POLLING_DEFAULTS} from './polling';
import {routes} from './routes';
import type {SessionIdentity} from './session';

/**
 * Query options shared by the shell and the screens: one cache entry per route + identity, so
 * the sidebar badges and the Command Center never fetch the same projection twice.
 * Field names are the Python projections (snake_case); objects stay loose.
 */

export const capabilitiesSchema = z.looseObject({
  module_statuses: z.record(z.string(), z.looseObject({
    module_id: z.string(),
    display_name: z.string().optional(),
    runtime_status: z.string(),
    configured: z.boolean().optional(),
    worker_ready: z.boolean().optional(),
    blocking_reason: z.string().nullable().optional(),
    required_action: z.string().nullable().optional(),
  })),
});

export const overviewSchema = z.looseObject({
  total_runs: z.number().default(0),
  total_attempts: z.number().default(0),
  running_runs: z.number(),
  failed_runs: z.number(),
  processed_assets: z.number().default(0),
  normalized_outputs: z.number().default(0),
  entity_outputs: z.number().default(0),
  needs_review: z.number().default(0),
  quarantined_assets: z.number().default(0),
  attention: z.array(z.looseObject({
    kind: z.string(),
    run_id: z.string().optional(),
    source_display_name: z.string().nullable().optional(),
    count: z.number().optional(),
    message: z.string().optional(),
  })),
});

export const candidatesSchema = z.looseObject({items: z.array(z.looseObject({state: z.string().optional()}))});
export const reviewQueueSchema = z.looseObject({total: z.number(), counts: z.record(z.string(), z.number()).default({})});

const countMap = z.record(z.string(), z.number()).default({});
export const dashboardSchema = z.looseObject({
  connector_count: z.number(),
  available_connector_count: z.number(),
  source_summary: z.looseObject({status: z.string(), total: z.number().optional(), by_lifecycle: countMap}),
  run_summary: z.looseObject({status: z.string(), total: z.number().optional(), by_state: countMap}),
  asset_summary: z.looseObject({status: z.string(), total: z.number().optional(), by_eligibility: countMap}),
  approval_summary: z.looseObject({status: z.string(), awaiting_review: z.number().optional(), approved_not_published: z.number().optional()}),
  manifest_summary: z.looseObject({status: z.string(), current: z.number(), total: z.number()}).optional(),
});

export const layer2RunsSchema = z.looseObject({
  items: z.array(z.looseObject({
    run_id: z.string(),
    state: z.string(),
    is_latest_attempt: z.boolean().optional(),
    source_display_name: z.string().nullable().optional(),
    started_at: z.string().nullable().optional(),
    module_progress: z.record(z.string(), z.looseObject({total: z.number(), succeeded: z.number()})).optional(),
    step_counts: z.record(z.string(), z.number()).optional(),
  })),
  next_cursor: z.string().nullable().optional(),
});

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.principalId, session.roles.join(',')];

export const queries = {
  health: () => ({queryKey: ['health'], queryFn: ({signal}: {signal: AbortSignal}) => getHealth(signal), refetchInterval: POLL.health, ...POLLING_DEFAULTS}),
  layer2Capabilities: (session: SessionIdentity) => ({queryKey: ['layer2-capabilities', ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Capabilities, {schema: capabilitiesSchema, signal}), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
  layer3Status: (session: SessionIdentity) => ({queryKey: ['layer3-status', ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => getLayer3Status(signal), refetchInterval: POLL.health, ...POLLING_DEFAULTS}),
  knowledgeCapabilities: (session: SessionIdentity) => ({queryKey: ['knowledge-capabilities', ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => getKnowledgeCapabilities(signal), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
  layer2Overview: (session: SessionIdentity) => ({queryKey: ['layer2-overview', ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Overview, {schema: overviewSchema, signal}), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
  candidates: (session: SessionIdentity) => ({queryKey: ['candidates', ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.candidates, {schema: candidatesSchema, signal}), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
  m08OpenReviews: (session: SessionIdentity) => ({queryKey: ['m08-open', ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.qualityReviewItems, {schema: reviewQueueSchema, query: {state: 'OPEN', limit: 1}, signal}), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
  dashboard: (session: SessionIdentity) => ({queryKey: ['dashboard', ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.dashboard, {schema: dashboardSchema, signal}), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
  catalogManifests: (session: SessionIdentity) => ({queryKey: ['catalog-manifests', ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => getCatalogManifests(signal), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
  layer2Runs: (session: SessionIdentity) => ({queryKey: ['layer2-runs', 50, ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Runs, {schema: layer2RunsSchema, query: {page_size: 50}, signal}), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
  recentAudit: (session: SessionIdentity) => ({queryKey: ['audit', 'recent', 10, ...scopeOf(session)], queryFn: ({signal}: {signal: AbortSignal}) => getAudit({page_size: 10}, signal), refetchInterval: POLL.static, ...POLLING_DEFAULTS}),
};
