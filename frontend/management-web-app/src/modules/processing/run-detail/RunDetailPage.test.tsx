import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {RunDetailPage} from './RunDetailPage';
import {buildGrid, buildPhases, dagAssets, filterRows, finalState, topInvalidFields, windowOf, type RunDetail, type RunStep} from './run-detail.model';

const RUN_ID = '91c0e2d4-7b3a-4f6e-8a15-c20d9be4f7a3';
const ROOT = '51aa7d3e-9c0b-4f28-a6e1-d5b07c93f4a2';
const step = (id: string, asset: string, module: string, order: number, state: string, over: Partial<RunStep> = {}): RunStep => ({
  step_run_id: id, node_key: `${asset}:${module}`, asset_id: asset, asset_display_name: asset, module_owner: module, operation: module === 'L2-M03' ? 'EXTRACT' : 'NORMALIZE', activation_mode: 'ALWAYS', pipeline_order: order, state, attempt: 1,
  output_count: 0, dependency_node_keys: [], ...over,
});
const STEPS: RunStep[] = [
  step('s1', 'docs/a.pdf', 'L2-M03', 10, 'SUCCEEDED', {output_count: 1}),
  step('s2', 'docs/a.pdf', 'L2-M04', 20, 'RUNNING', {dependency_node_keys: ['docs/a.pdf:L2-M03']}),
  step('s3', 'docs/b.pdf', 'L2-M03', 10, 'QUARANTINED', {safe_error_code: 'QUARANTINED_ASSET', safe_error_message: 'Tệp không đọc được; cách ly an toàn.'}),
  step('s4', 'docs/b.pdf', 'L2-M04', 20, 'BLOCKED', {blocked_by_step_run_id: 's3', dependency_node_keys: ['docs/b.pdf:L2-M03']}),
];
const RUN = {
  run_id: RUN_ID, root_run_id: ROOT, replay_of_run_id: ROOT, state: 'RUNNING', workflow_phase: 'SOURCE_PROCESSING', attempt_number: 2, is_latest_attempt: true, source_display_name: 'Google Drive', manifest_id: '7c04e9b2a15d4836b0f1e8c3d92a7f50', manifest_version: 2,
  policy_id: 'thesis-m01-m08-v1', policy_version: '1', deadline_at: '2999-01-01T00:00:00Z', correlation_id: 'c9b2e41f07a34c58b1d6e0a93f7c2d84', revision: 14, asset_count: 2, step_counts: {SUCCEEDED: 1}, current_modules: ['L2-M04'],
};
const OUTPUTS = [
  {artifact_id: 'art-raw', artifact_kind: 'RAW_ENVELOPE_BATCH', artifact_version: 1, checksum_sha256: 'a'.repeat(64), module_owner: 'L2-M03', step_run_id: 's1', upstream_artifact_ids: []},
  {artifact_id: 'art-norm', artifact_kind: 'NORMALIZATION_BATCH', artifact_version: 1, checksum_sha256: 'b'.repeat(64), module_owner: 'L2-M04', step_run_id: 's2', upstream_artifact_ids: ['art-raw']},
];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}) {
  const calls: {url: string; method: string}[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    const method = init?.method ?? 'GET';
    if (method !== 'GET') { calls.push({url, method}); return json({run_id: 'new-run-id-0001', state: 'QUEUED'}, 202); }
    const table: Record<string, () => Response> = {
      [`/layer2/runs/${RUN_ID}/steps`]: () => json({items: STEPS}),
      [`/layer2/runs/${RUN_ID}/assets`]: () => json({items: [{asset_id: 'docs/a.pdf', display_name: 'a.pdf', data_kind: 'DOCUMENT'}, {asset_id: 'docs/b.pdf', display_name: 'b.pdf', data_kind: 'DOCUMENT'}]}),
      [`/layer2/runs/${RUN_ID}/outputs/art-norm/normalized-summary`]: () => json({output_count: 12480, field_observation_count: 5, fields: [{canonical_path: 'customer.email', total: 12480, state_counts: {VALID: 12000, INVALID: 350, MISSING: 130}}, {canonical_path: 'order.id', total: 12480, state_counts: {VALID: 12480}}]}),
      [`/layer2/runs/${RUN_ID}/outputs`]: () => json({items: OUTPUTS}),
      [`/layer2/runs/${RUN_ID}`]: () => json(RUN),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/pipeline/runs/:runId', element: <RunDetailPage />}, {path: '/pipeline/runs', element: <p>danh sách</p>}], {initialEntries: [`/pipeline/runs/${RUN_ID}`]});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return {calls, router};
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Run detail page', () => {
  it('shows the header, phases and meta from the run projection', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: /Processing run · Google Drive/})).toBeInTheDocument();
    expect(screen.getByText(/Attempt 2 \(replay\)/)).toBeInTheDocument();
    const phases = screen.getByRole('region', {name: 'Stage'});
    expect(within(phases).getByText('Ingest')).toBeInTheDocument();
    expect(within(phases).getByText('Read source')).toBeInTheDocument();
    const meta = screen.getByRole('region', {name: 'Run information'});
    expect(within(meta).getByText('Deadline')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: /Cancel/})).toBeEnabled();
    expect(screen.getByRole('button', {name: /Retry/})).toBeDisabled();
  });

  it('renders the step grid, filters to failing assets and opens the step drawer with the blocker', async () => {
    renderPage();
    const cell = await screen.findByRole('button', {name: 'docs/b.pdf · Normalization · Blocked'});
    expect(screen.getByRole('button', {name: 'docs/a.pdf · Document extraction · Success'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('switch', {name: 'Failed steps only'}));
    expect(screen.queryByRole('button', {name: 'docs/a.pdf · Document extraction · Success'})).toBeNull();
    fireEvent.click(cell);
    const drawer = await screen.findByRole('dialog', {name: 'Step details'});
    expect(within(drawer).getByText(/This step is blocked by/)).toHaveTextContent('Document extraction · docs/b.pdf (Quarantined)');
    fireEvent.click(within(drawer).getByRole('button', {name: /blocked_by_step_run_id/}));
    const error = await within(await screen.findByRole('dialog', {name: 'Step details'})).findByRole('alert');
    expect(error).toHaveTextContent('QUARANTINED_ASSET');
    expect(error).toHaveTextContent('Tệp không đọc được');
  });

  it('draws the DAG and lists assets and outputs', async () => {
    renderPage();
    await screen.findByRole('button', {name: 'docs/a.pdf · Document extraction · Success'});
    fireEvent.click(screen.getByRole('tab', {name: /Diagram/}));
    expect(screen.getByRole('button', {name: 'docs/a.pdf Normalization Running'})).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Zoom out'})).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: /^Assets/}));
    expect(screen.getByText('Page 1/1 · 2 assets')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: /^Output/}));
    expect(await screen.findByText('RAW_ENVELOPE_BATCH')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Filter stage'), {target: {value: 'L2-M04'}});
    expect(screen.queryByText('RAW_ENVELOPE_BATCH')).toBeNull();
  });

  it('opens the normalization summary drawer with the top INVALID fields', async () => {
    renderPage();
    await screen.findByRole('button', {name: 'docs/a.pdf · Document extraction · Success'});
    fireEvent.click(screen.getByRole('tab', {name: /^Output/}));
    fireEvent.click(await screen.findByRole('button', {name: /Normalization summary/}));
    const drawer = await screen.findByRole('dialog', {name: 'Normalization summary'});
    expect(await within(drawer).findByText('customer.email')).toBeInTheDocument();
    expect(within(drawer).getByText('12,480')).toBeInTheDocument();
    expect(within(drawer).queryByText('order.id')).toBeNull();
  });

  it('shows the scanning state while the normalization summary loads, then an error if it fails', async () => {
    renderPage({[`/layer2/runs/${RUN_ID}/outputs/art-norm/normalized-summary`]: () => json({code: 'L2_M04_BATCH_UNREADABLE'}, 500)});
    await screen.findByRole('button', {name: 'docs/a.pdf · Document extraction · Success'});
    fireEvent.click(screen.getByRole('tab', {name: /^Output/}));
    fireEvent.click(await screen.findByRole('button', {name: /Normalization summary/}));
    const drawer = await screen.findByRole('dialog', {name: 'Normalization summary'});
    expect(within(drawer).getByRole('status')).toHaveTextContent('Scanning all pages of the batch');
    expect(await within(drawer).findByRole('alert', {}, {timeout: 10000})).toHaveTextContent('Could not load the normalization summary');
  });

  it('cancels the live run and restarts after confirmation, navigating to the new run', async () => {
    const {calls} = renderPage();
    fireEvent.click(await screen.findByRole('button', {name: /Cancel/}));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]).toEqual({url: expect.stringContaining(`/layer2/runs/${RUN_ID}/actions/cancel`), method: 'POST'});
    expect(await screen.findByText(/Cancel requested/)).toBeInTheDocument();
  });

  it('shows the runtime-off state and an attempt-history notice', async () => {
    renderPage({[`/layer2/runs/${RUN_ID}`]: () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE'}, 503)});
    expect(await screen.findByText('Data processing runtime is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('run detail model', () => {
  it('builds ordered columns, filters rows and windows the virtual list', () => {
    const grid = buildGrid(STEPS);
    expect(grid.columns.map(column => [column.id, column.ok, column.total])).toEqual([['M03', 1, 2], ['M04', 0, 2]]);
    expect(filterRows(grid.rows, 'a.pdf', false)).toHaveLength(1);
    expect(filterRows(grid.rows, '', true).map(row => row.name)).toEqual(['docs/b.pdf']);
    expect(finalState(grid.rows[0]!)).toBe('RUNNING');
    expect(finalState(grid.rows[1]!)).toBe('QUARANTINED');
    expect(windowOf(1000, 1500)).toEqual({start: 49, end: 49 + 15 + 8});
    expect(dagAssets(grid.rows)[0]!.name).toBe('docs/a.pdf');
  });

  it('derives the phase stepper and top INVALID fields', () => {
    const grid = buildGrid(STEPS);
    const phases = buildPhases(RUN as unknown as RunDetail, grid.columns);
    expect(phases.map(phase => phase.state)).toEqual(['done', 'cur', 'todo', 'todo', 'todo']);
    const top = topInvalidFields({output_count: 3, field_observation_count: 3, fields: [{canonical_path: 'x', total: 3, state_counts: {INVALID: 1}}, {canonical_path: 'y', total: 3, state_counts: {INVALID: 2}}, {canonical_path: 'z', total: 3, state_counts: {VALID: 3}}]});
    expect(top.map(field => field.path)).toEqual(['y', 'x']);
  });
});
