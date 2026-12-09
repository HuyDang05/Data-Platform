import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {canCancel, canRestart, canRetry, deadlineText, filterLineages, groupLineages, NO_FILTER, stepBuckets, type ProcessingRun} from './runs.model';
import {ProcessingRunsPage} from './ProcessingRunsPage';

const ROOT_DRIVE = '91c0e2aa-0000-7000-8000-000000000001';
const ROOT_MONGO = 'a0b1c2d3-0000-7000-8000-000000000002';
const run = (over: Partial<ProcessingRun> & {run_id: string; root_run_id: string}): ProcessingRun => ({
  state: 'SUCCEEDED', attempt_number: 1, is_latest_attempt: true, workflow_phase: 'SOURCE_PROCESSING', step_counts: {}, current_modules: [], asset_count: 0, completed_assets: 0, failed_assets: 0, in_progress_assets: 0, ...over,
});
const RUNS = [
  run({run_id: '91c0e2aa-1', root_run_id: ROOT_DRIVE, state: 'FAILED', attempt_number: 1, is_latest_attempt: false, source_display_name: 'Google Drive', manifest_version: 3}),
  run({run_id: '91c0e2aa-2', root_run_id: ROOT_DRIVE, state: 'RUNNING', attempt_number: 2, is_latest_attempt: true, source_display_name: 'Google Drive', manifest_version: 3, policy_id: 'thesis-m01-m08-v1', policy_version: '1', asset_count: 130, completed_assets: 60, in_progress_assets: 70, step_counts: {SUCCEEDED: 4, RUNNING: 2, PENDING: 3}, current_modules: ['L2-M04'], deadline_at: '2999-01-01T00:00:00Z'}),
  run({run_id: 'a0b1c2d3-1', root_run_id: ROOT_MONGO, state: 'SUCCEEDED', source_display_name: 'Mongo-Commerce', manifest_version: 2, workflow_phase: 'READY_FOR_ENTITY_RESOLUTION', completion_label: 'M04 hoàn tất — sẵn sàng chọn cohort', completed_assets: 4, asset_count: 4}),
];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(runs: unknown = RUNS) {
  const calls: {url: string; method: string}[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    const method = init?.method ?? 'GET';
    if (method !== 'GET') { calls.push({url, method}); return json(url.includes('/actions/') ? {run_id: 'ffee0011-new', state: 'QUEUED'} : {deleted_attempts: 2, state: 'DELETED'}, url.includes('/actions/') ? 202 : 200); }
    if (url.endsWith('/layer2/runs')) return Array.isArray(runs) ? json({items: runs}) : (runs as () => Response)();
    return json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/pipeline/runs', element: <ProcessingRunsPage />}], {initialEntries: ['/pipeline/runs']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return calls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Processing runs page', () => {
  it('groups attempts into lineages and shows the latest attempt', async () => {
    renderPage();
    const table = await screen.findByRole('region', {name: 'Run list'});
    expect(await within(table).findByText('Google Drive')).toBeInTheDocument();
    expect(within(table).getByText('Mongo-Commerce')).toBeInTheDocument();
    expect(within(table).getByText('Attempt 2/2')).toBeInTheDocument();
    expect(within(table).getByText('4/9 steps')).toBeInTheDocument();
    expect(within(table).queryByText('Attempt 1/2')).toBeNull();
    fireEvent.click(within(table).getByRole('button', {name: 'Show earlier attempts (1)'}));
    expect(within(table).getByText('Attempt 1/2')).toBeInTheDocument();
    expect(within(table).getByRole('link', {name: /Open entity resolution gate/})).toHaveAttribute('href', '/pipeline/stages');
  });

  it('opens the run details from the source name and from an earlier attempt', async () => {
    renderPage();
    const table = await screen.findByRole('region', {name: 'Run list'});
    expect(await within(table).findByRole('link', {name: 'Google Drive'})).toHaveAttribute('href', '/pipeline/runs/91c0e2aa-2');
    expect(within(table).getByRole('link', {name: 'Mongo-Commerce'})).toHaveAttribute('href', '/pipeline/runs/a0b1c2d3-1');
    fireEvent.click(within(table).getByRole('button', {name: 'Show earlier attempts (1)'}));
    expect(within(table).getByRole('link', {name: 'Attempt 1/2'})).toHaveAttribute('href', '/pipeline/runs/91c0e2aa-1');
  });

  it('filters by state, phase and search text', async () => {
    renderPage();
    await screen.findByText('Google Drive');
    fireEvent.click(screen.getByRole('radio', {name: /Success/}));
    expect(screen.queryByText('Google Drive')).toBeNull();
    expect(screen.getByText('Mongo-Commerce')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', {name: /All/}));
    fireEvent.click(screen.getByRole('button', {name: /^Linked\d/}));
    expect(screen.getByText('No runs match the filters')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /^Linked\d/}));
    fireEvent.change(screen.getByLabelText('Search processing runs'), {target: {value: 'mongo'}});
    expect(screen.queryByText('Google Drive')).toBeNull();
  });

  it('cancels a running lineage with the real control route', async () => {
    const calls = renderPage();
    await screen.findByText('Google Drive');
    fireEvent.click(screen.getAllByRole('button', {name: 'Run actions'})[0]!);
    const menu = screen.getByRole('menu');
    expect(within(menu).getByRole('menuitem', {name: 'Retry'})).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(within(menu).getByRole('menuitem', {name: 'Cancel'}));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]).toEqual({url: expect.stringContaining('/layer2/runs/91c0e2aa-2/actions/cancel'), method: 'POST'});
    expect(await screen.findByText(/Cancel requested/)).toBeInTheDocument();
  });

  it('restarts after a confirmation that warns about the cost', async () => {
    const calls = renderPage();
    await screen.findByText('Mongo-Commerce');
    fireEvent.click(screen.getAllByRole('button', {name: 'Run actions'})[1]!);
    fireEvent.click(within(screen.getByRole('menu')).getByRole('menuitem', {name: 'Restart from scratch'}));
    const dialog = await screen.findByRole('alertdialog');
    expect(within(dialog).getByText(/reprocesses all 4 assets/)).toBeInTheDocument();
    fireEvent.click(within(document.body).getByRole('button', {name: 'Restart from scratch'}));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]!.url).toContain('/layer2/runs/a0b1c2d3-1/actions/restart');
    expect(await screen.findByText(/new run ffee/)).toBeInTheDocument();
  });

  it('requires typing the first 8 characters of the run id before deleting a lineage', async () => {
    const calls = renderPage();
    await screen.findByText('Google Drive');
    fireEvent.click(screen.getAllByRole('button', {name: 'Run actions'})[0]!);
    fireEvent.click(within(screen.getByRole('menu')).getByRole('menuitem', {name: 'Delete lineage'}));
    const ok = await screen.findByRole('button', {name: 'Delete lineage'});
    expect(ok).toBeDisabled();
    fireEvent.change(screen.getByLabelText('Confirm run_id'), {target: {value: '91c0e2aa'}});
    expect(ok).toBeEnabled();
    fireEvent.click(ok);
    await waitFor(() => expect(calls).toEqual([{url: expect.stringContaining('/layer2/runs/91c0e2aa-2'), method: 'DELETE'}]));
    expect(await screen.findByText(/Lineage deleted · Google Drive/)).toBeInTheDocument();
  });

  it('shows the runtime-off state', async () => {
    renderPage(() => json({code: 'LAYER2_RUNTIME_UNAVAILABLE'}, 503));
    expect(await screen.findByText('Data processing runtime is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('processing runs model', () => {
  it('derives control rules, step buckets and deadlines', () => {
    const live = RUNS[1]!;
    expect([canCancel(live), canRetry(live), canRestart(live)]).toEqual([true, false, false]);
    const failed = RUNS[0]!;
    expect([canCancel(failed), canRetry(failed), canRestart(failed)]).toEqual([false, true, true]);
    expect(stepBuckets({SUCCEEDED: 2, SKIPPED: 1, DISPATCHED: 1, FAILED: 1, PENDING: 2})).toEqual({done: 3, running: 1, failed: 1, pending: 2});
    expect(deadlineText({...live, deadline_at: new Date(Date.now() + 30 * 60000).toISOString()}, Date.now()).text).toBe('30 min left');
    expect(deadlineText({...live, deadline_at: new Date(Date.now() - 5 * 60000).toISOString()}, Date.now())).toMatchObject({overdue: true});
    expect(deadlineText(RUNS[2]!, Date.now()).text).toBe('—');
    const lineages = groupLineages(RUNS);
    expect(lineages).toHaveLength(2);
    expect(filterLineages(lineages, {...NO_FILTER, query: 'v2'})).toHaveLength(1);
  });
});
