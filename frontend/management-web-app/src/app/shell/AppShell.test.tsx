import {cleanup, render, screen, waitFor, within} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../providers';
import {AppShell} from './AppShell';
import {routeContext} from './navigation';

const HEALTH = {
  schema_version: '1.0', producer: 'data-platform-api', status: 'healthy',
  application: {application_name: 'data-platform', application_version: '0.1.0', source_revision: '4cd6b793aaaabbbbccccddddeeeeffff00001111', built_at: '2026-11-25T00:00:00Z', supported_migration_heads: ['f000_0001']},
  observed_at: '2026-11-25T03:32:05Z', correlation_id: 'c',
  checks: {operational_database: {status: 'up', duration_ms: 42}, migration: {status: 'compatible', duration_ms: 18}, broker: {status: 'up', duration_ms: 9}},
  scope: {worker_execution_checked: false},
};

const RUN_ID = '01a1e29f-4d87-77e6-96c6-af3dab1a4b34';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});
}

function backend(overrides: Record<string, () => Response> = {}) {
  const table: Record<string, () => Response> = {
    '/health': () => json(HEALTH),
    '/api/management/v1/layer2/capabilities': () => json({module_statuses: Object.fromEntries(['L2-M01', 'L2-M02', 'L2-M03', 'L2-M04', 'L2-M05', 'L2-M06', 'L2-M07', 'L2-M08'].map(id => [id, {module_id: id, runtime_status: id === 'L2-M07' ? 'NOT_CONFIGURED' : 'AVAILABLE', blocking_reason: id === 'L2-M07' ? 'L2-EMBEDDING-PROFILE-MISSING' : null}]))}),
    '/api/management/v1/layer3/status': () => json({capability: 'AVAILABLE', queue_depth: 0, retryable_jobs: 0, integrity_failures: 2, store_health: {'L3-M01': 'UP', 'L3-M02': 'UP', 'L3-M03': 'NOT_CONFIGURED'}, safe_error_codes: []}),
    '/api/management/v1/knowledge/capabilities': () => json({runtime_enabled: true, snapshot: {observed_at: '2026-11-25T03:32:05Z', capabilities: {CURATED: {state: 'AVAILABLE'}, VECTOR: {state: 'AVAILABLE'}, GRAPH: {state: 'AVAILABLE'}, LINEAGE: {state: 'AVAILABLE'}, POLICY: {state: 'BLOCKED'}}}, principal: {principal_id: 'operator', organization_id: 'thesis-org', roles: ['support_agent']}}),
    '/api/management/v1/layer2/overview': () => json({running_runs: 2, failed_runs: 1, attention: [{kind: 'FAILED_RUN', run_id: RUN_ID, source_display_name: 'Google Drive', message: 'Attempt hiện hành đã kết thúc do lỗi.'}]}),
    '/api/management/v1/candidates': () => json({items: [{state: 'PENDING_APPROVAL'}, {state: 'PUBLISHED'}]}),
    '/api/management/v1/layer2/quality-review/review-items': () => json({total: 332, counts: {OPEN: 332, DECIDED: 0}, items: []}),
    ...overrides,
  };
  return vi.fn(async (input: RequestInfo | URL) => {
    const path = String(input).split('?')[0] ?? '';
    const handler = table[path];
    return handler ? handler() : json({code: 'NOT_MOCKED'}, 404);
  });
}

function renderShell(path = '/pipeline/runs') {
  const router = createMemoryRouter([
    {path: '/', element: <AppShell />, children: [{path: '*', element: <p>Nội dung trang</p>}, {index: true, element: <p>Nội dung trang</p>}]},
  ], {initialEntries: [path]});
  return render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('App shell', () => {
  it('renders navigation, real counts and the aggregated status from live endpoints', async () => {
    vi.stubGlobal('fetch', backend());
    renderShell('/pipeline/runs');

    expect(screen.getByRole('link', {name: /Processing Runs/})).toHaveAttribute('aria-current', 'page');
    expect(await screen.findByText('2 đang chạy')).toBeInTheDocument();
    expect(await screen.findByText('332')).toBeInTheDocument();
    expect(screen.getByRole('link', {name: 'Duyệt & Publish (1)'})).toBeInTheDocument();
    expect(await screen.findByText('v0.1.0 · 4cd6b79')).toBeInTheDocument();
    // L3 integrity_failures > 0 and L2/L4 partial → degraded even though /health is healthy.
    const pill = await screen.findByRole('button', {name: 'Trạng thái hệ thống: Suy giảm'});

    await userEvent.click(pill);
    const popover = screen.getByRole('dialog', {name: 'Trạng thái hệ thống'});
    expect(within(popover).getByText('42 ms')).toBeInTheDocument();
    expect(within(popover).getByText('7/8 module sẵn sàng')).toBeInTheDocument();
    expect(within(popover).getByText('L3-M01 UP · L3-M02 UP · L3-M03 NOT_CONFIGURED')).toBeInTheDocument();
    expect(within(popover).getByText('4/5 năng lực AVAILABLE')).toBeInTheDocument();
  });

  it('keeps working when Layer 2 is not configured and Layer 3 is forbidden', async () => {
    vi.stubGlobal('fetch', backend({
      '/api/management/v1/layer2/capabilities': () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE', detail: 'Layer 2 runtime is not enabled'}, 503),
      '/api/management/v1/layer2/overview': () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE'}, 503),
      '/api/management/v1/layer3/status': () => json({code: 'MANAGEMENT_FORBIDDEN'}, 403),
    }));
    renderShell('/');
    await userEvent.click(await screen.findByRole('button', {name: /Trạng thái hệ thống:/}));
    const popover = screen.getByRole('dialog', {name: 'Trạng thái hệ thống'});
    await waitFor(() => expect(within(popover).getByText('NOT_CONFIGURED')).toBeInTheDocument());
    expect(within(popover).getByText('không có quyền')).toBeInTheDocument();
  });

  it('shows aggregated notifications and marks them read', async () => {
    vi.stubGlobal('fetch', backend());
    renderShell('/');
    const bell = await screen.findByRole('button', {name: /Thông báo — \d+ chưa đọc/});
    await userEvent.click(bell);
    const drawer = screen.getByRole('dialog', {name: 'Trung tâm thông báo'});
    expect(within(drawer).getByText('Run thất bại — Google Drive')).toBeInTheDocument();
    expect(within(drawer).getByText('Layer 3: integrity_failures = 2')).toBeInTheDocument();
    expect(within(drawer).getByText('332 kết quả M06 chờ duyệt')).toBeInTheDocument();
    await userEvent.click(within(drawer).getByRole('button', {name: /Đánh dấu đã đọc tất cả/}));
    expect(screen.getByRole('button', {name: 'Thông báo'})).toBeInTheDocument();
  });

  it('opens the command palette with ⌘K and jumps to a pasted id', async () => {
    vi.stubGlobal('fetch', backend());
    renderShell('/');
    await userEvent.keyboard('{Control>}k{/Control}');
    const input = screen.getByRole('combobox', {name: 'Command Palette'});
    await userEvent.type(input, RUN_ID);
    expect(screen.getByRole('option', {name: /Mở Run 01a1e29f…4b34/})).toHaveAttribute('aria-selected', 'true');
    await userEvent.keyboard('{Enter}');
    await waitFor(() => expect(screen.queryByRole('dialog', {name: 'Command Palette'})).not.toBeInTheDocument());
    const menu = screen.getByRole('navigation', {name: 'Menu'});
    expect(within(menu).getByRole('link', {name: /Processing Runs/})).toHaveAttribute('aria-current', 'page');
    expect(within(screen.getByRole('navigation', {name: 'Breadcrumb'})).getByText('01a1e29f…4b34')).toBeInTheDocument();
  });

  it('toggles the theme and collapses the sidebar', async () => {
    vi.stubGlobal('fetch', backend());
    renderShell('/');
    await userEvent.click(screen.getByRole('button', {name: 'Chuyển giao diện Light/Dark'}));
    expect(document.documentElement.dataset.theme).toBe('dark');
    await userEvent.click(screen.getByRole('button', {name: 'Thu gọn thanh bên'}));
    expect(screen.getByRole('button', {name: 'Mở rộng thanh bên'})).toBeInTheDocument();
    expect(localStorage.getItem('dp.control-plane.sidebar-collapsed.v1')).toBe('1');
  });
});

describe('route context', () => {
  it.each([
    ['/sources/connectors', 'connectors', ['Nguồn & Connector', 'Connector']],
    ['/sources/0193f2c1-aaaa-bbbb-cccc-1234567890ab', 'sources', ['Nguồn & Connector', 'Nguồn dữ liệu', '0193f2c1…90ab']],
    [`/pipeline/runs/${RUN_ID}`, 'runs', ['Pipeline', 'Processing Runs', '01a1e29f…4b34']],
    ['/', 'overview', ['Tổng quan hệ thống']],
  ])('maps %s', (path, key, crumbs) => {
    const context = routeContext(path);
    expect(context.item?.key).toBe(key);
    expect(context.crumbs.map(crumb => crumb.label)).toEqual(crumbs);
  });
});
