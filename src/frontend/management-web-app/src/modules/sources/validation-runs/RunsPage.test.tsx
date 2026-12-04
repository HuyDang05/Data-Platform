import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {filterRuns, hintFor, medianText, NO_FILTERS, outcomeFor, runStats, stateCounts} from './validation-runs.model';
import {RunsPage} from './RunsPage';

const NOW = Date.now();
const ago = (ms: number) => new Date(NOW - ms).toISOString();
const S1 = '8c1d5e07a3f24b91b6d0c45e92a7f813';
const S2 = '2b7e90c4d1a84f36a5e8b07c63d9f142';
const run = (id: string, over: object) => ({run_id: id, source_id: S1, kind: 'discover', state: 'SUCCEEDED', progress: 100, current_step: 'SUCCEEDED', created_at: ago(3600_000), completed_at: ago(3590_000), correlation_id: `corr-${id}-0123456789`, allowed_actions: [], ...over});
const RUNS = [
  run('run-live-000000000001', {state: 'RUNNING', progress: 50, current_step: 'RUNNING', completed_at: null, created_at: ago(30_000), allowed_actions: ['CANCEL']}),
  run('run-ok-0000000000002', {}),
  run('run-fail-00000000003', {source_id: S2, kind: 'validate', state: 'FAILED', current_step: 'VALIDATION_AUTH_FAILED', completed_at: ago(3_599_000)}),
  run('run-part-00000000004', {state: 'PARTIAL', current_step: 'PARTIAL_ASSETS_SKIPPED', allowed_actions: ['RETRY']}),
];
const SOURCES = [
  {source_id: S1, source_key: 'qh-commerce-mongo', display_name: 'Quang Huy Commerce', connector_key: 'mongodb', lifecycle: 'ACTIVE', validation_state: 'SUCCEEDED', discovery_state: 'SUCCEEDED', updated_at: ago(1000)},
  {source_id: S2, source_key: 'qh-cs-drive', display_name: 'CSKH Drive', connector_key: 'google-drive', lifecycle: 'ACTIVE', validation_state: 'FAILED', discovery_state: 'NOT_RUN', updated_at: ago(1000)},
];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(path = '/sources/runs', handler: (url: string, init?: RequestInit) => Response | undefined = () => undefined) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    const custom = handler(url, init);
    if (custom) return custom;
    if (init?.method === 'POST') return json({run_id: 'new-run'}, 202);
    if (url.endsWith('/runs')) return json({items: RUNS});
    if (url.endsWith('/sources')) return json({items: SOURCES});
    if (url.endsWith('/candidates')) return json({items: [{candidate_id: 'cand-1', source_id: S1, state: 'PENDING_APPROVAL'}]});
    return json({code: 'NOT_MOCKED'}, 404);
  });
  vi.stubGlobal('fetch', fetchMock);
  const router = createMemoryRouter([{path: '/sources/runs', element: <RunsPage />}, {path: '/sources/runs/:runId', element: <RunsPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: [path]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return fetchMock;
}

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Layer 1 runs', () => {
  it('lists real runs with source keys, KPIs and the state distribution', async () => {
    renderPage();
    const table = await screen.findByRole('region', {name: 'Run list'});
    expect(await within(table).findAllByText('qh-commerce-mongo')).toHaveLength(3);
    expect(within(table).getByText('qh-cs-drive')).toBeInTheDocument();
    expect(screen.getByText('4 runs')).toBeInTheDocument();
    const stats = document.querySelector('.vr__stats') as HTMLElement;
    expect(within(stats).getByText('running').previousSibling).toHaveTextContent('1');
    expect(within(stats).getByText('failed in 24h').previousSibling).toHaveTextContent('1');
    expect(within(table).getAllByRole('button', {name: / — /})).toHaveLength(4);
  });

  it('filters by kind and state and clears', async () => {
    renderPage();
    await within(await screen.findByRole('region', {name: 'Run list'})).findByText('qh-cs-drive');
    fireEvent.change(screen.getByLabelText('Kind'), {target: {value: 'validate'}});
    expect(within(screen.getByRole('region', {name: 'Run list'})).getAllByRole('button', {name: / — /})).toHaveLength(1);
    fireEvent.click(screen.getByRole('button', {name: 'Clear filters'}));
    fireEvent.change(screen.getByLabelText('Status'), {target: {value: 'PARTIAL'}});
    expect(within(screen.getByRole('region', {name: 'Run list'})).getAllByRole('button', {name: / — /})).toHaveLength(1);
  });

  it('cancels a live run and retries a partial one only where allowed', async () => {
    const fetchMock = renderPage();
    const live = (await screen.findByRole('button', {name: /Discovery qh-commerce-mongo — Running/})) as HTMLElement;
    expect(within(live).getByRole('button', {name: 'Cancel'})).toBeInTheDocument();
    expect(within(live).queryByRole('button', {name: 'Retry'})).toBeNull();
    fireEvent.click(within(live).getByRole('button', {name: 'Cancel'}));
    await waitFor(() => expect(fetchMock.mock.calls.some(call => String(call[0]).endsWith('/runs/run-live-000000000001/actions/cancel'))).toBe(true));
    const post = fetchMock.mock.calls.find(call => (call[1] as RequestInit | undefined)?.method === 'POST')!;
    expect(new Headers((post[1] as RequestInit).headers).get('Idempotency-Key')).toBeTruthy();
    expect(await screen.findByText(/Cancel requested for the run/)).toBeInTheDocument();
    const partial = screen.getByRole('button', {name: /Discovery qh-commerce-mongo — Partial/});
    expect(within(partial).getByRole('button', {name: 'Retry'})).toBeInTheDocument();
  });

  it('opens the drawer from the URL: failed validation shows code and hint', async () => {
    renderPage('/sources/runs/run-fail-00000000003');
    const drawer = await screen.findByRole('dialog');
    expect(await within(drawer).findByText('Run failed')).toBeInTheDocument();
    expect(within(drawer).getAllByText('VALIDATION_AUTH_FAILED').length).toBeGreaterThan(0);
    expect(within(drawer).getByText(/The source rejected the credentials/)).toBeInTheDocument();
    expect(within(drawer).getByRole('link', {name: 'View in audit log'})).toHaveAttribute('href', expect.stringContaining('/audit?correlation_id='));
  });

  it('links a successful discovery to its pending candidate', async () => {
    renderPage('/sources/runs/run-ok-0000000000002');
    const drawer = await screen.findByRole('dialog');
    expect(await within(drawer).findByText('Candidate created — awaiting review')).toBeInTheDocument();
    expect(within(drawer).getByRole('link', {name: /Open candidate/})).toHaveAttribute('href', '/sources/approvals/cand-1');
  });

  it('shows a retryable error state', async () => {
    renderPage('/sources/runs', url => (url.endsWith('/runs') ? json({code: 'GATEWAY_FAILED'}, 400) : undefined));
    expect(await screen.findByRole('alert', {}, {timeout: 15000})).toHaveTextContent('Could not load runs');
    expect(screen.getByRole('button', {name: /Retry/})).toBeInTheDocument();
  });
});

describe('runs model', () => {
  const items = RUNS as never;
  it('computes counts, stats, filters and hints', () => {
    expect(stateCounts(items).find(item => item.state === 'RUNNING')?.n).toBe(1);
    const stats = runStats(items, NOW);
    expect(stats).toMatchObject({running: 1, failed24h: 1});
    expect(stats.medianMs).toBeGreaterThan(0);
    expect(medianText(12_600)).toBe('12.6 s');
    expect(filterRuns(items, {...NO_FILTERS, source: S2})).toHaveLength(1);
    expect(hintFor('DEADLINE_EXPIRED', 'EXPIRED')).toMatch(/expired/);
    expect(outcomeFor(RUNS[1] as never, false).title).toBe('Discovery completed');
    expect(outcomeFor(RUNS[1] as never, true).candidateLink).toBe(true);
  });
});
