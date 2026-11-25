import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {AlertsPage} from './AlertsPage';
import {buildAlerts, byModule, donutGradient, EMPTY_HISTORY, groupByCode, hideAlert, HIDE_MS, isHidden, observe, resolvedRows, RESOLVED_TTL_MS, severityCounts, topCodes, type AlertInputs} from './alertsModel';

const RUN_ID = '91c0e2d4-7b3a-4f6e-8a15-c20d9be4f7a3';
const HEALTH = {
  schema_version: '1.0', status: 'healthy', application: {application_name: 'x', application_version: '0.1.0', source_revision: 'a'.repeat(40), built_at: 'x', supported_migration_heads: []},
  observed_at: '2026-11-25T03:00:00Z', correlation_id: 'corr-health', checks: {operational_database: {status: 'up', duration_ms: 5}, migration: {status: 'compatible', duration_ms: 5}, broker: {status: 'up', duration_ms: 5}}, scope: {worker_execution_checked: false},
};
const STEPS = [
  {step_run_id: 's1', node_key: 'a:M04', asset_id: 'a', asset_display_name: 'CS-0498_doi-tra.pdf', module_owner: 'L2-M04', state: 'FAILED', attempt: 2, safe_error_code: 'L2-M04-SCHEMA-CONTRACT-VIOLATION', safe_error_message: 'Kết quả chuẩn hóa vi phạm hợp đồng schema.', pipeline_order: 20},
  {step_run_id: 's2', node_key: 'a:M05', asset_id: 'a', asset_display_name: 'CS-0498_doi-tra.pdf', module_owner: 'L2-M05', state: 'BLOCKED', attempt: 1, pipeline_order: 30},
  {step_run_id: 's3', node_key: 'b:M05', asset_id: 'b', asset_display_name: 'CS-0499.pdf', module_owner: 'L2-M05', state: 'BLOCKED', attempt: 1, pipeline_order: 30},
];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}) {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    const table: Record<string, () => Response> = {
      [`/layer2/runs/${RUN_ID}/steps`]: () => json({items: STEPS}),
      '/layer2/runs': () => json({items: [{run_id: RUN_ID, root_run_id: RUN_ID, state: 'FAILED', is_latest_attempt: true, attempt_number: 2, source_display_name: 'Google Drive', correlation_id: 'c9b2e41f07a34c58b1d6e0a93f7c2d84'}]}),
      '/runs': () => json({items: [{run_id: 'l1-old', source_id: 's1', kind: 'VALIDATE', state: 'FAILED', created_at: '2026-11-24T08:00:00Z'}, {run_id: 'l1-new', source_id: 's1', kind: 'VALIDATE', state: 'SUCCEEDED', created_at: '2026-11-24T09:00:00Z'}, {run_id: 'l1-disc', source_id: 's1', kind: 'DISCOVER', state: 'PARTIAL', created_at: '2026-11-24T09:30:00Z'}]}),
      '/sources': () => json({items: [{source_id: 's1', source_key: 'qh-cs-drive', display_name: 'Drive CSKH', connector_key: 'google-drive', lifecycle: 'ACTIVE', validation_state: 'SUCCEEDED', discovery_state: 'SUCCEEDED', updated_at: 'x'}]}),
      '/health': () => json(HEALTH),
      '/layer3/status': () => json({capability: 'DEGRADED', queue_depth: 7, retryable_jobs: 3, integrity_failures: 2, store_health: {'L3-M01': 'UP', 'L3-M03': 'NOT_CONFIGURED'}, safe_error_codes: []}),
      '/layer2/capabilities': () => json({module_statuses: {'L2-M07': {module_id: 'L2-M07', runtime_status: 'NOT_CONFIGURED', blocking_reason: 'Thiếu profile embedding dense.'}}}),
      '/knowledge/capabilities': () => json({runtime_enabled: true, snapshot: {observed_at: 'x', capabilities: {CURATED: {state: 'AVAILABLE'}}}, principal: {principal_id: 'p', organization_id: 'o', roles: []}}),
      '/layer2/overview': () => json({total_runs: 1, total_attempts: 2, running_runs: 0, failed_runs: 1, processed_assets: 0, quarantined_assets: 3, attention: []}),
      '/quality-review/review-items': () => json({total: 773, counts: {OPEN: 773}}),
      '/candidates': () => json({items: [{candidate_id: 'cand-1', source_id: 's1', state: 'PENDING_APPROVAL', publication_blockers: ['BUSINESS_OWNER_REQUIRED']}]}),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/monitoring/alerts', element: <AlertsPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/monitoring/alerts']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Alerts page', () => {
  it('aggregates alerts from status APIs, ordered by severity, with KPI counts', async () => {
    renderPage();
    const list = await screen.findByRole('region', {name: 'Cảnh báo đang mở'}, {timeout: 10000});
    expect(await within(list).findByText('Layer 3 phát hiện lỗi toàn vẹn (integrity_failures = 2)')).toBeInTheDocument();
    expect(within(list).getByText('Bước M04 thất bại: CS-0498_doi-tra.pdf')).toBeInTheDocument();
    expect(within(list).getByText('2 bước bị chặn bởi bước lỗi phía trước')).toBeInTheDocument();
    expect(within(list).getByText('3 asset được cách ly an toàn')).toBeInTheDocument();
    expect(within(list).getByText('Discovery nguồn Drive CSKH hoàn tất một phần')).toBeInTheDocument();
    expect(within(list).queryByText(/Validate nguồn/)).toBeNull();
    expect(within(list).getByText('773 kết quả chờ người duyệt')).toBeInTheDocument();
    expect(within(list).getByText('L3-M03 chưa cấu hình')).toBeInTheDocument();
    expect(within(list).getByText('Candidate bị chặn publish: thiếu Business owner')).toBeInTheDocument();
    const titles = within(list).getAllByRole('button', {name: /./}).map(row => row.getAttribute('aria-label'));
    expect(titles.indexOf('Layer 3 phát hiện lỗi toàn vẹn (integrity_failures = 2)')).toBeLessThan(titles.indexOf('3 asset được cách ly an toàn'));
  });

  it('opens the drawer, hides an alert for one hour and moves it to the resolved tab', async () => {
    renderPage();
    const row = await screen.findByRole('button', {name: 'Layer 3 phát hiện lỗi toàn vẹn (integrity_failures = 2)'}, {timeout: 10000});
    fireEvent.click(row);
    const drawer = await screen.findByRole('dialog', {name: 'Chi tiết cảnh báo'});
    expect(within(drawer).getByText('integrity_failures')).toBeInTheDocument();
    expect(within(drawer).getByText('Lần đầu quan sát')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /Ẩn cảnh báo này 1 giờ/}));
    expect(await screen.findByText(/Đã ẩn cảnh báo 1 giờ/)).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Layer 3 phát hiện lỗi toàn vẹn (integrity_failures = 2)'})).toBeNull();
    fireEvent.click(screen.getByRole('tab', {name: /Đã xử lý/}));
    const done = screen.getByRole('region', {name: 'Đã xử lý'});
    expect(within(done).getByText('Đã ẩn 1 giờ')).toBeInTheDocument();
  });

  it('groups open alerts by error code', async () => {
    renderPage();
    await screen.findByRole('button', {name: '3 asset được cách ly an toàn'}, {timeout: 10000});
    fireEvent.click(screen.getByRole('tab', {name: /Theo mã lỗi/}));
    const groups = screen.getByRole('region', {name: 'Theo mã lỗi'});
    fireEvent.click(within(groups).getByRole('button', {name: /L2-M04-SCHEMA-CONTRACT-VIOLATION/}));
    expect(within(groups).getAllByText('Bước M04 thất bại: CS-0498_doi-tra.pdf')).toHaveLength(2);
  });
});

describe('alerts model', () => {
  const base: AlertInputs = {runs: [], steps: {}, layer1Runs: [], sourceNames: new Map(), health: undefined, layer3: undefined, capabilities: undefined, knowledge: undefined, openReviews: 0, quarantinedAssets: 0, candidates: []};
  it('is empty when every signal is healthy and counts severities, codes and modules', () => {
    expect(buildAlerts(base)).toEqual([]);
    const alerts = buildAlerts({...base, quarantinedAssets: 3, openReviews: 10, layer3: {capability: 'AVAILABLE', queue_depth: 0, retryable_jobs: 0, integrity_failures: 2, store_health: {'L3-M01': 'UP'}, safe_error_codes: ['X']} as never});
    expect(severityCounts(alerts)).toEqual({danger: 1, warning: 2, review: 10, neutral: 0});
    expect(topCodes(alerts).map(item => item.code).sort()).toEqual(['L3-INTEGRITY-FAILURE', 'QUARANTINED_ASSET', 'X']);
    expect(topCodes(alerts).some(item => item.code === 'REVIEW_BACKLOG')).toBe(false);
    expect(byModule(alerts).map(item => item.module).sort()).toEqual(['L3', 'M03']);
    expect(groupByCode(alerts)[0]?.sev).toBe('danger');
    expect(donutGradient([])).toBe('var(--color-neutral-bg)');
    expect(donutGradient([{n: 1, color: 'red'}])).toContain('conic-gradient(red 0.00%');
  });

  it('tracks first/last observation, expires resolved entries after 24h and honours hide windows', () => {
    const [alert] = buildAlerts({...base, quarantinedAssets: 1});
    let history = observe(EMPTY_HISTORY, [alert!], 1000);
    history = observe(history, [alert!], 5000);
    expect(history.seen[alert!.id]).toMatchObject({first: 1000, last: 5000});
    const gone = observe(history, [], 6000);
    expect(resolvedRows(gone, [], 6000, ms => `t${ms}`)).toEqual([expect.objectContaining({note: 'Hết xuất hiện lúc t5000'})]);
    expect(observe(history, [], 5000 + RESOLVED_TTL_MS + 1).seen).toEqual({});
    const hidden = hideAlert(history, alert!.id, 6000);
    expect(isHidden(hidden, alert!.id, 6001)).toBe(true);
    expect(isHidden(hidden, alert!.id, 6000 + HIDE_MS)).toBe(false);
    expect(resolvedRows(hidden, [alert!], 6001, String)[0]?.note).toBe('Đã ẩn 1 giờ');
  });
});
