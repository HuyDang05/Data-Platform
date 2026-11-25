import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';
import type {Health, HealthCheck} from '../../../shared/api/schemas';

const nullable = z.string().nullable().optional();

export const platformHealthSchema = z.looseObject({
  environment_profile: z.string().default(''),
  database_readiness: z.string().default(''),
  artifact_store_readiness: z.string().default(''),
  encryption: z.looseObject({mode: z.string().default(''), key_version: z.string().default('')}).optional(),
  m05_index_status: z.string().default(''),
  worker_recovery_status: z.string().default(''),
  contract_status: z.string().default(''),
  layer3_handoff_status: z.string().default(''),
  final_publication_blockers: z.array(z.string()).default([]),
  outbox_depth: z.number().default(0),
  oldest_pending_publication: nullable,
  quarantined_artifacts: z.number().default(0),
  reconciliation_anomalies: z.array(z.string()).default([]),
});
export type PlatformHealth = z.infer<typeof platformHealthSchema>;

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;
export const healthQueries = {
  platform: (session: SessionIdentity) => ({
    queryKey: ['monitoring', 'platform-health', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.layer2PlatformHealth, {schema: platformHealthSchema, signal}),
    refetchInterval: POLL.health,
    ...POLLING_DEFAULTS,
  }),
  /** M06 readiness — only the model block (Gemini config) is shown here. */
  semantic: (session: SessionIdentity) => ({
    queryKey: ['monitoring', 'semantic-model', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.semanticReadiness, {schema: semanticModelSchema, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
  /** M07 readiness — only the dense profile is shown here. */
  chunking: (session: SessionIdentity) => ({
    queryKey: ['monitoring', 'chunking-profile', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.chunkingReadiness, {schema: chunkingProfileSchema, signal}),
    refetchInterval: POLL.running,
    ...POLLING_DEFAULTS,
  }),
};

const semanticModelSchema = z.looseObject({
  model: z.looseObject({
    status: z.string().default('DISABLED'), provider: nullable, model: nullable, mode: z.string().default('RULE_ONLY'),
    requests_per_minute: z.number().optional(), daily_request_limit: z.number().optional(), max_calls_per_step: z.number().optional(),
  }).optional(),
});
const chunkingProfileSchema = z.looseObject({
  profiles: z.looseObject({
    dense: z.looseObject({ready: z.boolean().default(false), reason: nullable, dimension: z.number().optional(), device: nullable, dtype: nullable, loaded: z.boolean().optional(), model_id: nullable}).nullable().optional(),
  }).nullable().optional(),
});

// ---- overall status -------------------------------------------------------------------------
export type OverallStatus = 'healthy' | 'degraded' | 'unhealthy';
export const OVERALL: Record<OverallStatus, {label: string; badge: string; tone: 'success' | 'warning' | 'danger'}> = {
  healthy: {label: 'Hệ thống ổn định', badge: 'HEALTHY', tone: 'success'},
  degraded: {label: 'Hệ thống suy giảm', badge: 'DEGRADED', tone: 'warning'},
  unhealthy: {label: 'Hệ thống có sự cố', badge: 'UNHEALTHY', tone: 'danger'},
};

export const INFRA = [
  {key: 'operational_database', title: 'Cơ sở dữ liệu vận hành', icon: 'db'},
  {key: 'migration', title: 'Migration', icon: 'pkg'},
  {key: 'broker', title: 'Message broker', icon: 'plug'},
] as const;
export type InfraKey = (typeof INFRA)[number]['key'];

const CHECK_OK = new Set(['up', 'compatible']);
export const checkOk = (check: HealthCheck) => CHECK_OK.has(check.status);
export const CHECK_LABEL: Record<string, string> = {up: 'Hoạt động', compatible: 'Tương thích', down: 'Ngừng', incompatible: 'Không tương thích', unknown: 'Không rõ'};

/** One sentence on why the foundation status is what it is, built only from the observed checks. */
export function overallWhy(health: Health): string {
  const bad = INFRA.filter(item => !checkOk(health.checks[item.key]));
  if (bad.length === 0) return 'Cơ sở dữ liệu, migration và broker đều phản hồi bình thường.';
  return `${bad.map(item => `${item.title} (${CHECK_LABEL[health.checks[item.key].status] ?? health.checks[item.key].status})`).join(', ')} không đạt.`;
}

// ---- sparkline (client-side samples) ---------------------------------------------------------
export const MAX_SAMPLES = 20;
export type Samples = Record<InfraKey, number[]>;
export const EMPTY_SAMPLES: Samples = {operational_database: [], migration: [], broker: []};
export function appendSamples(current: Samples, health: Health): Samples {
  const next = {...current};
  for (const {key} of INFRA) next[key] = [...current[key], health.checks[key].duration_ms].slice(-MAX_SAMPLES);
  return next;
}
export const SPARK = {width: 132, height: 32, pad: 3};
export function sparkPoints(values: readonly number[]): {points: string; last: {x: number; y: number} | null} {
  if (values.length === 0) return {points: '', last: null};
  const max = Math.max(...values, 1);
  const min = Math.min(...values);
  const span = Math.max(max - min, 1);
  const step = values.length > 1 ? (SPARK.width - SPARK.pad * 2) / (values.length - 1) : 0;
  const coords = values.map((value, index) => ({x: SPARK.pad + index * step, y: SPARK.height - SPARK.pad - ((value - min) / span) * (SPARK.height - SPARK.pad * 2)}));
  return {points: coords.map(point => `${point.x.toFixed(1)},${point.y.toFixed(1)}`).join(' '), last: coords[coords.length - 1] ?? null};
}

// ---- helpers ---------------------------------------------------------------------------------------
export const READINESS_VARIANT = (value: string) => (value === 'READY' ? 'AVAILABLE' : value === 'REGISTERED' ? 'AVAILABLE' : value === 'PERSISTENT_REQUIRED' ? 'PENDING' : value === 'CANDIDATE' ? 'PENDING' : value.startsWith('BLOCKED') ? 'BLOCKED' : 'NOT_CONFIGURED');
export const lagText = (ms: number | null | undefined) => (ms == null ? '—' : ms < 1000 ? `${Math.round(ms)} ms` : `${(ms / 1000).toFixed(1).replace('.', ',')} s`);
export const STATE_LABEL: Record<string, string> = {AVAILABLE: 'Khả dụng', DEGRADED: 'Suy giảm', UNAVAILABLE: 'Không khả dụng', NOT_CONFIGURED: 'Chưa cấu hình', DISABLED: 'Tắt', UP: 'UP', DOWN: 'DOWN'};
export const MATURITY_DOT: Record<string, string> = {ACCEPTED: 'success', DRAFT: 'warning', BLOCKED: 'danger', MISSING: 'neutral'};
