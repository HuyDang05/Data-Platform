import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession, setSession, type Layer3Status} from '../../../shared/api';
import {StoragePage} from './StoragePage';
import {appendSamples, capabilityOf, EMPTY_SAMPLES, kpiValue, sparkPoints, storeEntries, syncRows} from './storage.model';

const STATUS = {
  capability: 'DEGRADED', queue_depth: 3, retryable_jobs: 1, integrity_failures: 2, publish_to_receipt_lag_ms: 1800, publish_to_current_lag_ms: 4200,
  store_health: {'L3-M01': 'UP', 'L3-M02': 'UP', 'L3-M03': 'NOT_CONFIGURED', 'L3-M04': 'UP'}, safe_error_codes: ['L3-INTEGRITY-FAILURE', 'L3-X-UNKNOWN'],
  jobs: [
    {job_id: 'job-done', scope_key: 'run-lineage:r2', manifest_id: 'm2', manifest_version: 1, state: 'COMPLETED', phase: 'DONE', planned_entry_count: 10, stores: [{store_module: 'L3-M01', total: 10, verified: 10, pending: 0, failed: 0}], created_at: '2026-11-30T01:00:00Z', updated_at: '2026-11-30T01:05:00Z'},
    {job_id: 'job-run', scope_key: 'run-lineage:r1', manifest_id: 'm1', manifest_version: 1, state: 'RUNNING', phase: 'WAITING', planned_entry_count: 1594, stores: [
      {store_module: 'L3-M02', total: 240, verified: 60, pending: 180, failed: 0},
      {store_module: 'L3-M01', total: 1000, verified: 500, pending: 499, failed: 1},
    ], created_at: '2026-11-30T01:50:00Z', updated_at: '2026-11-30T02:00:00Z'},
  ],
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

describe('[TC-UI-001][FR-15] Layer 3 sync page', () => {
  it('shows capability, store cards, KPIs with sparklines and safe error codes', async () => {
    renderPage();
    expect((await screen.findAllByText('Degraded')).length).toBeGreaterThan(0);
    expect(await screen.findByLabelText('Knowledge graph')).toHaveTextContent('Not configured');
    expect(screen.getByLabelText('Curated store')).toHaveTextContent('PostgreSQL');
    expect(screen.getByText('4.2')).toBeInTheDocument();
    expect(screen.getAllByRole('img', {name: /^Activity /})).toHaveLength(4);
    const codes = screen.getByRole('region', {name: 'Recent errors'});
    expect(within(codes).getByText('L3-INTEGRITY-FAILURE')).toBeInTheDocument();
    expect(within(codes).getByText(/Pulled records do not match the manifest checksum/)).toBeInTheDocument();
    expect(within(codes).getByText('L3-X-UNKNOWN')).toBeInTheDocument();
  });

  it('shows sync progress per manifest, running jobs first, with one bar per store', async () => {
    renderPage();
    const card = await screen.findByRole('region', {name: 'Sync progress by manifest'});
    const bars = await within(card).findAllByRole('progressbar');
    expect(bars[0]).toHaveAccessibleName('Progress Google Drive v1');
    expect(bars[0]).toHaveAttribute('aria-valuenow', '45');
    expect(within(card).getByText('Writing to store')).toBeInTheDocument();
    expect(within(card).getByText(/500\/1,000/)).toBeInTheDocument();
    expect(within(card).getByText(/1 error/, {selector: 'em'})).toBeInTheDocument();
    expect(within(card).getByText('Completed')).toBeInTheDocument();
    expect(bars[1]).toHaveAttribute('aria-valuenow', '100');
  });

  it('requires a reason, confirms by mode, then sends the command with an idempotency key', async () => {
    const calls = renderPage();
    const form = await screen.findByRole('region', {name: 'Resync'});
    fireEvent.click(within(form).getByRole('button', {name: /^Send command/}));
    expect(await within(form).findByText('Select a reason before sending.')).toBeInTheDocument();
    fireEvent.click(within(form).getByRole('radio', {name: /^Repair/}));
    fireEvent.change(within(form).getByLabelText('Reason'), {target: {value: 'POST_MIGRATION_CHECK'}});
    fireEvent.change(within(form).getByLabelText('Source'), {target: {value: 'run-lineage:r1'}});
    fireEvent.click(within(form).getByRole('button', {name: /^Send command/}));
    const dialog = await screen.findByRole('alertdialog', {name: 'Confirm Repair'});
    expect(within(dialog).getByText(/rewrites drifted records/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: 'Confirm and send'}));
    expect(await within(form).findByText('Resync result')).toBeInTheDocument();
    expect(within(form).getByText('Accepted')).toBeInTheDocument();
    const post = calls.find(call => call.url.endsWith('/layer3/resync'))!;
    expect(post.method).toBe('POST');
    expect(post.key).not.toBe('');
    expect(JSON.parse(post.body)).toEqual({mode: 'REPAIR', reason_code: 'POST_MIGRATION_CHECK', scope_key: 'run-lineage:r1'});
  });

  it('explains a rejected command and the REBUILD_NOT_POSSIBLE result', async () => {
    renderPage({'/layer3/resync': () => json({resync_id: 'rs-9', state: 'REBUILD_NOT_POSSIBLE', safe_error_code: 'L3-REBUILD-NOT-POSSIBLE'}, 202)});
    const form = await screen.findByRole('region', {name: 'Resync'});
    fireEvent.click(within(form).getByRole('radio', {name: /^Shadow rebuild/}));
    fireEvent.change(within(form).getByLabelText('Reason'), {target: {value: 'MANUAL_VERIFICATION'}});
    fireEvent.click(within(form).getByRole('button', {name: /^Send command/}));
    fireEvent.click(await screen.findByRole('button', {name: 'Confirm and send'}));
    expect(await within(form).findByText(/not eligible for a shadow rebuild/)).toBeInTheDocument();
    expect(within(form).getByText('L3-REBUILD-NOT-POSSIBLE')).toBeInTheDocument();
  });

  it('disables the command without the OPERATOR role', async () => {
    setSession({organizationId: 'thesis-org', principalId: 'auditor', roles: ['AUDITOR']});
    renderPage();
    const form = await screen.findByRole('region', {name: 'Resync'});
    expect(within(form).getByRole('button', {name: /^Send command/})).toBeDisabled();
    expect(within(form).getByText('Only the OPERATOR role can send commands')).toBeInTheDocument();
  });

  it('shows the not-configured and forbidden states', async () => {
    renderPage({'/layer3/status': () => json({code: 'LAYER3_M04_UNAVAILABLE'}, 503)});
    expect(await screen.findByText('Knowledge store is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
    cleanup();
    renderPage({'/layer3/status': () => json({code: 'MANAGEMENT_FORBIDDEN'}, 403)});
    expect(await screen.findByText('You are not authorized to view the knowledge store')).toBeInTheDocument();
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
    expect(kpiValue(status, 'lag_publish_to_receipt_ms')).toBe('1.8');
    expect(kpiValue({...status, publish_to_receipt_lag_ms: null}, 'lag_publish_to_receipt_ms')).toBe('—');
    expect(capabilityOf('NOT_MIGRATED').tone).toBe('danger');
    expect(capabilityOf('???').tone).toBe('neutral');
    expect(storeEntries(status).map(store => store.code)).toEqual(['L3-M01', 'L3-M02', 'L3-M03', 'L3-M04']);
  });

  it('turns sync jobs into rows: phase label, overall percent and stores in module order', () => {
    const rows = syncRows((STATUS as unknown as Layer3Status).jobs, scope => (scope === 'run-lineage:r1' ? 'Google Drive' : undefined));
    expect(rows.map(row => row.key)).toEqual(['job-run', 'job-done']);
    expect(rows[0]).toMatchObject({source: 'Google Drive', label: 'Writing to store', tone: 'running', verified: 560, total: 1240, failed: 1, percent: 45});
    expect(rows[0]!.stores.map(store => store.code)).toEqual(['L3-M01', 'L3-M02']);
    expect(rows[1]).toMatchObject({source: 'run-lineage:r2', label: 'Completed', tone: 'success', percent: 100, active: false});
    expect(syncRows([{...(STATUS as unknown as Layer3Status).jobs[0]!, state: 'FAILED_INTEGRITY'}], () => undefined)[0]).toMatchObject({label: 'Integrity errors', tone: 'danger'});
  });
});
