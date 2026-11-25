import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession, setSession, type Layer3Status} from '../../../shared/api';
import {StoragePage} from './StoragePage';
import {appendSamples, capabilityOf, EMPTY_SAMPLES, kpiValue, sparkPoints, storeEntries} from './storageModel';

const STATUS = {
  capability: 'DEGRADED', queue_depth: 3, retryable_jobs: 1, integrity_failures: 2, publish_to_receipt_lag_ms: 1800, publish_to_current_lag_ms: 4200,
  store_health: {'L3-M01': 'UP', 'L3-M02': 'UP', 'L3-M03': 'NOT_CONFIGURED', 'L3-M04': 'UP'}, safe_error_codes: ['L3-INTEGRITY-FAILURE', 'L3-X-UNKNOWN'],
};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, (init?: RequestInit) => Response> = {}) {
  const calls: {url: string; method: string; body: string; key: string}[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    const headers = new Headers(init?.headers);
    calls.push({url, method: init?.method ?? 'GET', body: String(init?.body ?? ''), key: headers.get('Idempotency-Key') ?? ''});
    const table: Record<string, (init?: RequestInit) => Response> = {
      '/layer3/status': () => json(STATUS),
      '/catalog/manifests': () => json({items: [{scope_key: 'run-lineage:r1', root_run_id: 'r1', source_id: 's', source_display_name: 'Google Drive', versions: [], head: null, current: null}], totals: {scopes: 1, current_manifests: 0, manifest_versions: 0, entries: 0, omissions: 0}, layer3: 'CONNECTED'}),
      '/layer3/resync': () => json({resync_id: 'rs-1234567890abcdef', state: 'ACCEPTED', safe_error_code: null}, 202),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!(init) : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/catalog/storage', element: <StoragePage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/catalog/storage']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return calls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Layer 3 sync page', () => {
  it('shows capability, store cards, KPIs with sparklines and safe error codes', async () => {
    renderPage();
    expect(await screen.findByText('capability · DEGRADED')).toBeInTheDocument();
    expect(await screen.findByLabelText('Store L3-M03')).toHaveTextContent('NOT_CONFIGURED');
    expect(screen.getByLabelText('Store L3-M01')).toHaveTextContent('Curated Data Store');
    expect(screen.getByText('1,8')).toBeInTheDocument();
    expect(screen.getByText('4,2')).toBeInTheDocument();
    expect(screen.getAllByRole('img', {name: /Biểu đồ .* qua các lần poll/})).toHaveLength(5);
    const codes = screen.getByRole('region', {name: 'Mã lỗi an toàn'});
    expect(within(codes).getByText('L3-INTEGRITY-FAILURE')).toBeInTheDocument();
    expect(within(codes).getByText(/Bản ghi sau khi kéo không khớp checksum/)).toBeInTheDocument();
    expect(within(codes).getByText('L3-X-UNKNOWN')).toBeInTheDocument();
  });

  it('requires a reason, confirms by mode, then sends the command with an idempotency key', async () => {
    const calls = renderPage();
    const form = await screen.findByRole('region', {name: 'Resync'});
    fireEvent.click(within(form).getByRole('button', {name: /Gửi lệnh resync/}));
    expect(await within(form).findByText('Chọn reason_code trước khi gửi lệnh.')).toBeInTheDocument();
    fireEvent.click(within(form).getByRole('radio', {name: /REPAIR/}));
    fireEvent.change(within(form).getByLabelText('reason_code'), {target: {value: 'POST_MIGRATION_CHECK'}});
    fireEvent.change(within(form).getByLabelText('scope_key'), {target: {value: 'run-lineage:r1'}});
    fireEvent.click(within(form).getByRole('button', {name: /Gửi lệnh resync/}));
    const dialog = await screen.findByRole('alertdialog', {name: 'Xác nhận resync REPAIR'});
    expect(within(dialog).getByText(/ghi lại các bản ghi sai lệch/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Gửi REPAIR'}));
    expect(await within(form).findByText('Kết quả resync')).toBeInTheDocument();
    expect(within(form).getByText('ACCEPTED')).toBeInTheDocument();
    const post = calls.find(call => call.url.endsWith('/layer3/resync'))!;
    expect(post.method).toBe('POST');
    expect(post.key).not.toBe('');
    expect(JSON.parse(post.body)).toEqual({mode: 'REPAIR', reason_code: 'POST_MIGRATION_CHECK', scope_key: 'run-lineage:r1'});
  });

  it('explains a rejected command and the REBUILD_NOT_POSSIBLE result', async () => {
    renderPage({'/layer3/resync': () => json({resync_id: 'rs-9', state: 'REBUILD_NOT_POSSIBLE', safe_error_code: 'L3-REBUILD-NOT-POSSIBLE'}, 202)});
    const form = await screen.findByRole('region', {name: 'Resync'});
    fireEvent.click(within(form).getByRole('radio', {name: /REBUILD_TEST/}));
    fireEvent.change(within(form).getByLabelText('reason_code'), {target: {value: 'MANUAL_VERIFICATION'}});
    fireEvent.click(within(form).getByRole('button', {name: /Gửi lệnh resync/}));
    fireEvent.click(await screen.findByRole('button', {name: 'Gửi REBUILD_TEST'}));
    expect(await within(form).findByText(/không đủ điều kiện dựng lại thử nghiệm/)).toBeInTheDocument();
    expect(within(form).getByText('L3-REBUILD-NOT-POSSIBLE')).toBeInTheDocument();
  });

  it('disables the command without the OPERATOR role', async () => {
    setSession({organizationId: 'thesis-org', principalId: 'auditor', roles: ['AUDITOR']});
    renderPage();
    const form = await screen.findByRole('region', {name: 'Resync'});
    expect(within(form).getByRole('button', {name: /Gửi lệnh resync/})).toBeDisabled();
    expect(within(form).getByText('Chỉ role OPERATOR mới gửi được lệnh')).toBeInTheDocument();
  });

  it('shows the not-configured and forbidden states', async () => {
    renderPage({'/layer3/status': () => json({code: 'LAYER3_M04_UNAVAILABLE'}, 503)});
    expect(await screen.findByText('Layer 3 catalog chưa bật', {}, {timeout: 15000})).toBeInTheDocument();
    cleanup();
    renderPage({'/layer3/status': () => json({code: 'MANAGEMENT_FORBIDDEN'}, 403)});
    expect(await screen.findByText('Bạn không có quyền xem trạng thái Layer 3')).toBeInTheDocument();
  });
});

describe('storage model', () => {
  it('accumulates at most 20 samples, draws sparklines and describes capability and stores', () => {
    const status = STATUS as unknown as Layer3Status;
    let samples = EMPTY_SAMPLES;
    for (let i = 0; i < 25; i += 1) samples = appendSamples(samples, {...status, queue_depth: i});
    expect(samples.queue_depth).toHaveLength(20);
    expect(samples.queue_depth[19]).toBe(24);
    expect(sparkPoints([]).points).toBe('');
    expect(sparkPoints([1, 5, 3]).last).not.toBeNull();
    expect(kpiValue(status, 'lag_publish_to_receipt_ms')).toBe('1,8');
    expect(kpiValue({...status, publish_to_receipt_lag_ms: null}, 'lag_publish_to_receipt_ms')).toBe('—');
    expect(capabilityOf('NOT_MIGRATED').tone).toBe('danger');
    expect(capabilityOf('???').tone).toBe('neutral');
    expect(storeEntries(status).map(store => store.code)).toEqual(['L3-M01', 'L3-M02', 'L3-M03', 'L3-M04']);
  });
});
