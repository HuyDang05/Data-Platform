import {cleanup, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {CommandCenterPage} from './CommandCenterPage';
import {moduleProgress, runSpark} from './command-center.model';

const RUN = '01a1e29f-4d87-77e6-96c6-af3dab1a4b34';
const HEALTH = {
  schema_version: '1.0', producer: 'data-platform-api', status: 'healthy',
  application: {application_name: 'data-platform', application_version: '0.1.0', source_revision: 'a'.repeat(40), built_at: '2026-11-25T00:00:00Z', supported_migration_heads: []},
  observed_at: '2026-11-25T03:32:05Z', correlation_id: 'c',
  checks: {operational_database: {status: 'up', duration_ms: 42}, migration: {status: 'compatible', duration_ms: 18}, broker: {status: 'up', duration_ms: 9}},
  scope: {worker_execution_checked: false},
};
const MODULES = Object.fromEntries(['L2-M01', 'L2-M02', 'L2-M03', 'L2-M04', 'L2-M05', 'L2-M06', 'L2-M07', 'L2-M08'].map(id => [id, {module_id: id, runtime_status: 'AVAILABLE', worker_ready: id !== 'L2-M07'}]));

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
}

function backend(overrides: Record<string, () => Response> = {}) {
  const table: Record<string, () => Response> = {
    '/health': () => json(HEALTH),
    '/api/management/v1/dashboard': () => json({
      connector_count: 15, available_connector_count: 2,
      source_summary: {status: 'AVAILABLE', total: 2, by_lifecycle: {ACTIVE: 2}},
      run_summary: {status: 'AVAILABLE', total: 4, by_state: {SUCCEEDED: 4}},
      asset_summary: {status: 'AVAILABLE', total: 134, by_eligibility: {ELIGIBLE: 130, OUT_OF_SCOPE: 4}},
      approval_summary: {status: 'AVAILABLE', awaiting_review: 0, approved_not_published: 0},
      manifest_summary: {status: 'AVAILABLE', current: 2, total: 5},
      platform_health: {status: 'NOT_OBSERVED'}, recent_activity: [],
    }),
    '/api/management/v1/layer2/overview': () => json({total_runs: 2, total_attempts: 5, running_runs: 1, failed_runs: 1, processed_assets: 130, normalized_outputs: 130, entity_outputs: 128, needs_review: 0, quarantined_assets: 0, attention: [{kind: 'FAILED_RUN', run_id: RUN, source_display_name: 'Google Drive', message: 'Attempt hiện hành đã kết thúc do lỗi.'}]}),
    '/api/management/v1/layer2/capabilities': () => json({module_statuses: MODULES}),
    '/api/management/v1/layer3/status': () => json({capability: 'AVAILABLE', queue_depth: 0, retryable_jobs: 0, integrity_failures: 0, publish_to_receipt_lag_ms: null, publish_to_current_lag_ms: null, store_health: {'L3-M01': 'UP', 'L3-M02': 'UP', 'L3-M03': 'UP'}, safe_error_codes: []}),
    '/api/management/v1/knowledge/capabilities': () => json({runtime_enabled: true, snapshot: {observed_at: 'x', capabilities: {CURATED: {state: 'AVAILABLE'}, VECTOR: {state: 'AVAILABLE'}, GRAPH: {state: 'AVAILABLE'}, LINEAGE: {state: 'AVAILABLE'}, POLICY: {state: 'AVAILABLE'}}}, principal: {principal_id: 'operator', organization_id: 'thesis-org', roles: ['support_agent']}}),
    '/api/management/v1/catalog/manifests': () => json({layer3: 'CONNECTED', totals: {scopes: 2, current_manifests: 2, manifest_versions: 2, entries: 22560, omissions: 332}, items: [
      {scope_key: 'run-lineage:a', root_run_id: 'a', source_id: 's1', source_display_name: 'Mongo-Commerce', versions: [], head: null, current: {manifest_id: 'm1', version: 1, lifecycle: 'PUBLISHED', completeness: 'COMPLETE', report_id: 'r1', gate: 'PASS', evaluated_at: null}},
      {scope_key: 'run-lineage:b', root_run_id: 'b', source_id: 's2', source_display_name: 'File-Unstructured', versions: [], head: null, current: {manifest_id: 'm2', version: 1, lifecycle: 'PUBLISHED', completeness: 'PARTIAL', report_id: 'r2', gate: 'REVIEW_REQUIRED', evaluated_at: null}},
    ]}),
    '/api/management/v1/layer2/quality-review/review-items': () => json({total: 332, counts: {OPEN: 332}, items: []}),
    '/api/management/v1/layer2/runs': () => json({items: [
      {run_id: 'r-1', state: 'SUCCEEDED', is_latest_attempt: true, started_at: '2026-11-17T02:29:07Z', module_progress: {'L2-M02': {total: 10, succeeded: 10}, 'L2-M04': {total: 10, succeeded: 10}}},
      {run_id: RUN, state: 'RUNNING', is_latest_attempt: true, started_at: '2026-11-18T14:39:07Z', module_progress: {'L2-M03': {total: 120, succeeded: 87}, 'L2-M04': {total: 120, succeeded: 80}}},
    ]}),
    '/api/management/v1/audit': () => json({sources: {L1: 'CONNECTED'}, next_cursor: null, items: [{audit_id: 'a1', layer: 'L1', action: 'MANIFEST_PUBLISHED', timestamp: '2026-11-16T04:31:14Z', outcome: 'COMMITTED', resource: '01a1d851-e53c-7826-afa2-1b6bd24cbcb6', correlation_id: '94ed0b9f-77b0-48cb-9122-a830e08dc7a0'}]}),
    ...overrides,
  };
  return vi.fn(async (input: RequestInfo | URL) => {
    const handler = table[String(input).split('?')[0] ?? ''];
    return handler ? handler() : json({code: 'NOT_MOCKED'}, 404);
  });
}

function renderPage() {
  const router = createMemoryRouter([{path: '/', element: <div className="dp-shell"><CommandCenterPage /></div>}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/']});
  return render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => localStorage.clear());
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Command Center', () => {
  it('renders every card from real endpoint values', async () => {
    vi.stubGlobal('fetch', backend());
    renderPage();
    const flow = await screen.findByRole('region', {name: 'Data flow'});
    expect(await within(flow).findByText('2 active')).toBeInTheDocument();
    expect(within(flow).getByText('130 eligible assets')).toBeInTheDocument();
    expect(await within(flow).findByText('current manifests')).toBeInTheDocument();
    expect(await within(flow).findByText('1 failed')).toBeInTheDocument();
    expect(await within(flow).findByText('Mongo-Commerce')).toBeInTheDocument();
    expect(within(flow).getByText('Review')).toBeInTheDocument();
    expect(within(flow).getByText('passed')).toBeInTheDocument();
    expect(await within(flow).findByText('no integrity errors')).toBeInTheDocument();
    const assets = await screen.findByRole('link', {name: /Eligible assets/});
    expect(await within(assets).findByText('130')).toBeInTheDocument();
    expect(within(assets).getByText('/ 134')).toBeInTheDocument();
    expect(within(assets).getByText('97% of discovered assets')).toBeInTheDocument();
    const attention = screen.getByRole('region', {name: 'Needs attention'});
    expect(await within(attention).findByText('Processing run Google Drive failed')).toBeInTheDocument();
    expect(await within(attention).findByText('332 results awaiting review')).toBeInTheDocument();
    const outputs = screen.getByRole('region', {name: 'Processing outputs'});
    expect(await within(outputs).findByText('Document extraction')).toBeInTheDocument();
    expect(within(outputs).getByText('90/130')).toBeInTheDocument();
    const latest = screen.getByRole('region', {name: 'Latest processing runs'});
    expect(within(latest).getAllByRole('row')).toHaveLength(3);
    expect(await screen.findByTitle('MANIFEST_PUBLISHED')).toHaveTextContent('Publish source');
  });

  it('isolates Layer 2 being off and shows the not-configured state per card', async () => {
    const off = () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE', detail: 'Layer 2 runtime is not enabled'}, 503);
    vi.stubGlobal('fetch', backend({
      '/api/management/v1/layer2/overview': off,
      '/api/management/v1/layer2/capabilities': off,
      '/api/management/v1/layer2/runs': off,
      '/api/management/v1/layer2/quality-review/review-items': off,
      '/api/management/v1/catalog/manifests': off,
    }));
    renderPage();
    const attention = await screen.findByRole('region', {name: 'Needs attention'});
    expect(await within(attention).findByText('Data processing is unavailable')).toBeInTheDocument();
    expect((await screen.findAllByText('LAYER2_RUNTIME_UNAVAILABLE')).length).toBeGreaterThan(2);
    expect(await screen.findByText('2 active')).toBeInTheDocument();
  });

  it('shows the empty attention state when nothing needs action', async () => {
    vi.stubGlobal('fetch', backend({
      '/api/management/v1/layer2/overview': () => json({total_runs: 2, running_runs: 0, failed_runs: 0, attention: []}),
      '/api/management/v1/layer2/quality-review/review-items': () => json({total: 0, counts: {}, items: []}),
    }));
    renderPage();
    expect(await screen.findByText('Nothing needs attention')).toBeInTheDocument();
  });
});

describe('overview model', () => {
  it('derives module progress and the run spark from current runs only', () => {
    const runs = {items: [
      {run_id: 'old', state: 'FAILED', is_latest_attempt: false, module_progress: {'L2-M02': {total: 5, succeeded: 0}}},
      {run_id: 'a', state: 'RUNNING', is_latest_attempt: true, started_at: '2', module_progress: {'L2-M02': {total: 4, succeeded: 1}}},
      {run_id: 'b', state: 'SUCCEEDED', is_latest_attempt: true, started_at: '1', module_progress: {'L2-M02': {total: 6, succeeded: 6}}},
    ]};
    expect(moduleProgress(runs)).toEqual([{module: 'M02', total: 10, succeeded: 7, running: 3}]);
    expect(runSpark(runs).map(item => item.variant)).toEqual(['success', 'running']);
  });
});
