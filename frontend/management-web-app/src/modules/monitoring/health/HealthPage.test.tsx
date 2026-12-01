import {cleanup, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import type {Health} from '../../../shared/api/schemas';
import {HealthPage} from './HealthPage';
import {appendSamples, EMPTY_SAMPLES, lagText, MAX_SAMPLES, overallWhy, sparkPoints} from './health.model';

const HEALTH = {
  schema_version: '1.0', status: 'degraded',
  application: {name: 'data-platform', version: '0.1.0', source_revision: 'aaefcdbb1234', built_at: '2026-11-25T00:00:00Z', supported_migration_heads: ['l2w5_0001']},
  observed_at: '2026-11-25T03:32:05Z', correlation_id: 'e41a07c9b2f34d58a1c6903f7be2d514',
  checks: {operational_database: {status: 'up', duration_ms: 42}, migration: {status: 'compatible', duration_ms: 18}, broker: {status: 'down', duration_ms: 1500, error_code: 'BROKER_TIMEOUT'}},
  scope: {worker_execution_checked: false},
};
const MODULES = Object.fromEntries(['L2-M01', 'L2-M07'].map(id => [id, {module_id: id, display_name: id === 'L2-M07' ? 'Chunking and embedding' : 'Processing workflow', runtime_status: id === 'L2-M07' ? 'NOT_CONFIGURED' : 'AVAILABLE', configured: id !== 'L2-M07', worker_ready: id !== 'L2-M07',
  blocking_reason: id === 'L2-M07' ? 'Thiếu profile embedding dense.' : null, required_action: id === 'L2-M07' ? 'Đặt EMBEDDING_PROFILE rồi khởi động lại worker.' : null}]));
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    const table: Record<string, () => Response> = {
      '/health': () => json(HEALTH, 503),
      '/layer2/capabilities': () => json({module_statuses: MODULES}),
      '/layer2/platform-health': () => json({environment_profile: 'development', database_readiness: 'READY', artifact_store_readiness: 'READY', encryption: {mode: 'AES_256_GCM_ENVELOPE', key_version: 'k1'}, m05_index_status: 'PERSISTENT_REQUIRED', worker_recovery_status: 'REGISTERED', contract_status: 'CANDIDATE', layer3_handoff_status: 'BLOCKED_INCOMPLETE_LAYER2', final_publication_blockers: ['L2-M06', 'L2-M07'], outbox_depth: 3, oldest_pending_publication: null, quarantined_artifacts: 0, reconciliation_anomalies: []}),
      '/layer3/status': () => json({capability: 'DEGRADED', queue_depth: 2, retryable_jobs: 1, integrity_failures: 2, publish_to_receipt_lag_ms: 420, publish_to_current_lag_ms: 5200, store_health: {'L3-M01': 'UP', 'L3-M02': 'DOWN'}, safe_error_codes: ['L3-INTEGRITY-FAILED']}),
      '/knowledge/capabilities': () => json({runtime_enabled: true, snapshot: {observed_at: 'x', capabilities: {CURATED: {state: 'AVAILABLE', maturity: 'ACCEPTED', contract_version: '1.0', checkpoint_ref: 'cp-curated-0001', reason_code: 'OK'}, VECTOR: {state: 'UNAVAILABLE', maturity: 'MISSING', reason_code: 'L4_VECTOR_MISSING'}}}, principal: {principal_id: 'p', organization_id: 'o', roles: []}}),
      '/semantic-enrichment/readiness': () => json({available: true, mode: 'RULE_ONLY', model: {status: 'KEY_MISSING', mode: 'RULE_ONLY', requests_per_minute: 5, daily_request_limit: 200, max_calls_per_step: 20}, items: [], bindings: []}),
      '/chunking-embedding/readiness': () => json({available: true, items: [], ready_sources: 0, policy: null, profiles: {lexical: {ready: true, execution_kind: 'LOCAL_CPU'}, dense: {ready: false, reason: 'Thiếu model BAAI/bge-m3', dimension: 1024, device: 'cpu', dtype: 'float32', loaded: false, model_id: 'BAAI/bge-m3'}}}),
      ...over,
    };
    const key = Object.keys(table).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/monitoring/health', element: <HealthPage />}], {initialEntries: ['/monitoring/health']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Health page', () => {
  it('shows the overall status with the failing check and the infrastructure cards', async () => {
    renderPage();
    const overall = await screen.findByRole('status', {name: 'Overall status'});
    expect(await within(overall).findByText('System degraded')).toBeInTheDocument();
    expect(within(overall).getByText('Task queue (Down) failing.')).toBeInTheDocument();
    const infra = screen.getByRole('region', {name: 'Infrastructure'});
    expect(within(infra).getByText('BROKER_TIMEOUT')).toBeInTheDocument();
    expect(within(infra).getAllByRole('img', {name: 'Response time 1 latest'})).toHaveLength(3);
  });

  it('lists processing stages with the blocking reason, the knowledge store and knowledge query', async () => {
    renderPage();
    const stages = await screen.findByRole('region', {name: 'Processing stages'});
    expect(await within(stages).findByText('Thiếu profile embedding dense.')).toBeInTheDocument();
    expect(within(stages).getByText('To do:')).toBeInTheDocument();
    expect(within(stages).getByText('Chunking & indexing')).toBeInTheDocument();
    const l3 = screen.getByRole('region', {name: 'Knowledge store'});
    expect(await within(l3).findByText('Vector index')).toBeInTheDocument();
    expect(within(l3).getByText('L3-INTEGRITY-FAILED')).toBeInTheDocument();
    expect(within(l3).getByText('5.2 s')).toBeInTheDocument();
    const l4 = screen.getByRole('region', {name: 'Knowledge Query'});
    expect(await within(l4).findByText('L4_VECTOR_MISSING')).toBeInTheDocument();
  });

  it('shows the model cards (rules only, dense model not loaded) and isolates a failing endpoint to its own card', async () => {
    renderPage({'/layer3/status': () => json({code: 'LAYER3_M04_UNAVAILABLE'}, 503)});
    const models = await screen.findByRole('region', {name: 'AI models'});
    expect(await within(models).findByText('Rules only, no model-based understanding')).toBeInTheDocument();
    expect(within(models).getByText('Model not loaded — keyword search only.')).toBeInTheDocument();
    expect(await screen.findByText('Knowledge store is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
    expect(screen.getByRole('status', {name: 'Overall status'})).toHaveTextContent('System degraded');
  });
});

describe('health model', () => {
  it('keeps the last 20 samples per check and projects sparkline points', () => {
    let samples = EMPTY_SAMPLES;
    for (let i = 0; i < 25; i += 1) samples = appendSamples(samples, {...HEALTH, checks: {...HEALTH.checks, operational_database: {status: 'up', duration_ms: i}}} as unknown as Health);
    expect(samples.operational_database).toHaveLength(MAX_SAMPLES);
    expect(samples.operational_database[0]).toBe(5);
    expect(sparkPoints([]).last).toBeNull();
    const spark = sparkPoints([10, 20, 15]);
    expect(spark.points.split(' ')).toHaveLength(3);
    expect(spark.last?.x).toBeCloseTo(129);
    expect(lagText(420)).toBe('420 ms');
    expect(lagText(null)).toBe('—');
    expect(overallWhy({...HEALTH, checks: {...HEALTH.checks, broker: {status: 'up', duration_ms: 1}}} as unknown as Health)).toMatch(/responding normally/);
  });
});
