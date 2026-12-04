import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';

/**
 * Alerts is a client-side aggregation (the backend has no alert store). Instead of importing the
 * models of the Pipeline and Sources modules, it reads the few fields it needs through its own
 * lean, loose schemas and its own query keys (module isolation, README rule 9).
 */
const nullable = z.string().nullable().optional();
const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const alertRunSchema = z.looseObject({
  run_id: z.string(),
  state: z.string(),
  is_latest_attempt: z.boolean().default(true),
  attempt_number: z.number().default(1),
  source_display_name: nullable,
  workflow_phase: z.string().optional(),
  deadline_at: nullable,
  correlation_id: nullable,
});
export type AlertRun = z.infer<typeof alertRunSchema>;

export const alertStepSchema = z.looseObject({
  step_run_id: z.string(),
  node_key: z.string(),
  asset_display_name: z.string().default(''),
  module_owner: z.string(),
  state: z.string(),
  attempt: z.number().default(0),
  safe_error_code: nullable,
  safe_error_message: nullable,
});
export type AlertStep = z.infer<typeof alertStepSchema>;

export interface ModuleStatus {runtime_status: string; blocking_reason?: string | null; required_action?: string | null; display_name?: string}
export type ModuleStatuses = Record<string, ModuleStatus | undefined>;

const l1RunSchema = z.looseObject({
  run_id: z.string(), source_id: z.string().optional(), kind: z.string(), state: z.string(), created_at: z.string(),
  terminal_code: nullable, error_code: nullable,
});
const candidateSchema = z.looseObject({candidate_id: z.string(), source_id: z.string(), state: z.string(), publication_blockers: z.array(z.string()).default([])});
const sourceSchema = z.looseObject({source_id: z.string(), source_key: z.string(), display_name: z.string()});

const MAX_STEP_PAGES = 15;
const stepPageSchema = z.looseObject({items: z.array(alertStepSchema), next_cursor: nullable});

export const alertFeeds = {
  l2Runs: (session: SessionIdentity) => ({
    queryKey: ['alerts', 'l2-runs', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2Runs, {schema: z.looseObject({items: z.array(alertRunSchema)}), query: {page_size: 200}, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
  steps: (session: SessionIdentity, runId: string) => ({
    queryKey: ['alerts', 'l2-run-steps', runId, ...scopeOf(session)],
    queryFn: async ({signal}: {signal: AbortSignal}) => {
      const items: AlertStep[] = [];
      let cursor: string | undefined;
      for (let page = 0; page < MAX_STEP_PAGES; page += 1) {
        const data = await apiGet(routes.layer2RunSteps(runId), {schema: stepPageSchema, query: {page_size: 200, cursor}, signal});
        items.push(...data.items);
        if (!data.next_cursor) break;
        cursor = data.next_cursor;
      }
      return {items};
    },
    refetchInterval: false as const,
    ...POLLING_DEFAULTS,
  }),
  l1Runs: (session: SessionIdentity) => ({
    queryKey: ['alerts', 'l1-runs', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer1Runs, {schema: z.looseObject({items: z.array(l1RunSchema)}), signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
  candidates: (session: SessionIdentity) => ({
    queryKey: ['alerts', 'candidates', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.candidates, {schema: z.looseObject({items: z.array(candidateSchema)}), query: {page_size: 200}, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
  sources: (session: SessionIdentity) => ({
    queryKey: ['alerts', 'sources', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.sources, {schema: z.looseObject({items: z.array(sourceSchema)}), query: {page_size: 200}, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
};
