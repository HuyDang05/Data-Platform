import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {PipelinePage} from './PipelinePage';
import {aggregateModule, buildDiagram, capabilityGroups, policiesInUse, type PipelineStep} from './pipelineModel';

const RUN = '01a1e29f-4d87-77e6-96c6-af3dab1a4b34';
const step = (owner: string, asset: string, state: string, mode = 'ALWAYS'): PipelineStep => ({module_owner: owner, asset_id: asset, state, activation_mode: mode});
const STEPS = [
  step('L2-M02', 'r1', 'SUCCEEDED'), step('L2-M04', 'r1', 'SUCCEEDED'), step('L2-M05', 'r1', 'SUCCEEDED', 'MANUAL'),
  step('L2-M03', 'd1', 'SUCCEEDED'), step('L2-M04', 'd1', 'RUNNING'), step('L2-M05', 'd1', 'PENDING', 'MANUAL'), step('L2-M07', 'd1', 'PENDING', 'MANUAL'),
];
const MODULES = Object.fromEntries(['L2-M01', 'L2-M02', 'L2-M03', 'L2-M04', 'L2-M05', 'L2-M06', 'L2-M07', 'L2-M08'].map(id => [id, {
  module_id: id, implementation_status: 'IMPLEMENTED', production_status: 'PENDING_LIVE_EVIDENCE', runtime_status: id === 'L2-M07' ? 'NOT_CONFIGURED' : 'AVAILABLE', worker_ready: id !== 'L2-M07',
  blocking_reason: id === 'L2-M07' ? 'Thiếu profile embedding dense.' : null, required_action: id === 'L2-M07' ? 'Đặt EMBEDDING_PROFILE rồi khởi động lại worker.' : null,
}]));
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(overrides: Record<string, () => Response> = {}) {
  const table: Record<string, () => Response> = {
    '/layer2/overview': () => json({total_runs: 2, total_attempts: 5, running_runs: 1, failed_runs: 1, processed_assets: 130, normalized_outputs: 130, entity_outputs: 128, needs_review: 0, quarantined_assets: 3, attention: [{kind: 'FAILED_RUN', run_id: RUN, source_display_name: 'Google Drive', message: 'Attempt hiện hành đã kết thúc do lỗi.'}, {kind: 'QUARANTINED_ASSET', count: 3, message: 'Có nhánh asset đã được cách ly an toàn.'}]}),
    '/layer2/capabilities': () => json({module_statuses: MODULES, modules: {'L2-M02': [{provider: 'MongoDB', status: 'IMPLEMENTED'}, {provider: 'PostgreSQL', status: 'PLANNED_NOT_IMPLEMENTED'}], 'L2-M03': [{capability: 'PDF', status: 'IMPLEMENTED'}, {capability: 'OCR', status: 'PLANNED_NOT_IMPLEMENTED'}]}}),
    '/layer2/runs': () => json({items: [{run_id: RUN, state: 'RUNNING', is_latest_attempt: true, source_display_name: 'Google Drive', policy_id: 'thesis-m01-m08-v1', policy_version: '1', attempt_number: 3}, {run_id: 'old', state: 'FAILED', is_latest_attempt: false}]}),
    [`/layer2/runs/${RUN}/steps`]: () => json({items: STEPS}),
    ...overrides,
  };
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    const key = Object.keys(table).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/pipeline', element: <PipelinePage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/pipeline']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

beforeEach(() => { localStorage.clear(); resetSession(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Pipeline overview page', () => {
  it('draws both lanes from real steps, KPIs, gates and the module table', async () => {
    renderPage();
    const diagram = await screen.findByRole('region', {name: 'Sơ đồ pipeline'});
    expect(await within(diagram).findByText('Bản ghi (MongoDB)')).toBeInTheDocument();
    expect(within(diagram).getByText('Tài liệu (Google Drive)')).toBeInTheDocument();
    expect(within(diagram).getByRole('link', {name: 'M01 Orchestrator'})).toHaveTextContent('2 run · 5 attempt');
    expect(await within(diagram).findAllByRole('button', {name: /MANUAL/})).toHaveLength(3);
    expect(await screen.findByText('Run hiện hành')).toBeInTheDocument();
    expect(screen.getByText('130')).toBeInTheDocument();
    const table = screen.getByRole('region', {name: 'Trạng thái module'});
    expect(within(table).getAllByText(/^M0\d$/)).toHaveLength(8);
  });

  it('expands blocking_reason and required_action only for a blocked module', async () => {
    renderPage();
    const table = await screen.findByRole('region', {name: 'Trạng thái module'});
    expect(within(table).queryByText('blocking_reason')).toBeNull();
    fireEvent.click(await within(table).findByRole('button', {name: /M07/}));
    expect(within(table).getByText('Thiếu profile embedding dense.')).toBeInTheDocument();
    expect(within(table).getByText(/EMBEDDING_PROFILE/)).toBeInTheDocument();
  });

  it('lists route capabilities, the policy in use and attention items from the backend', async () => {
    renderPage();
    const caps = await screen.findByRole('complementary', {name: 'Năng lực theo route'});
    expect(await within(caps).findByText('MongoDB')).toBeInTheDocument();
    expect(within(caps).getByText('OCR')).toBeInTheDocument();
    expect(await screen.findByText('thesis-m01-m08-v1')).toBeInTheDocument();
    const attention = screen.getByRole('region', {name: 'Cần chú ý'});
    expect(within(attention).getByRole('link', {name: 'Xem run'})).toHaveAttribute('href', `/pipeline/runs/${RUN}`);
    expect(within(attention).getByText('FAILED_RUN')).toBeInTheDocument();
  });

  it('shows the Layer 2 runtime-off state with the start command', async () => {
    renderPage({'/layer2/overview': () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE'}, 503), '/layer2/capabilities': () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE'}, 503)});
    expect(await screen.findByText('Layer 2 runtime chưa bật', {}, {timeout: 15000})).toBeInTheDocument();
    expect(screen.getByText('python scripts/dev_management.py')).toBeInTheDocument();
    expect(screen.queryByRole('region', {name: 'Sơ đồ pipeline'})).toBeNull();
  });
});

describe('pipeline model', () => {
  it('aggregates module steps into a node state', () => {
    expect(aggregateModule([step('L2-M04', 'a', 'SUCCEEDED'), step('L2-M04', 'b', 'RUNNING')], undefined)).toMatchObject({state: 'RUNNING', text: '1/2 bước', running: true});
    expect(aggregateModule([step('L2-M04', 'a', 'SUCCEEDED'), step('L2-M04', 'b', 'FAILED')], undefined).state).toBe('FAILED');
    expect(aggregateModule([step('L2-M07', 'a', 'PENDING')], {runtime_status: 'NOT_CONFIGURED'}).state).toBe('NOT_CONFIGURED');
    expect(aggregateModule([], {runtime_status: 'DISABLED'})).toMatchObject({state: 'DISABLED', text: '—', dim: true});
  });

  it('places MANUAL gates before the manual modules of each lane and shows both lanes when no run exists', () => {
    const diagram = buildDiagram({steps: STEPS, stepsTruncated: false, capabilities: {}, totalRuns: 2, totalAttempts: 5});
    expect(diagram.gates.map(gate => gate.id).sort()).toEqual(['documents-M05', 'documents-M07', 'records-M05']);
    const empty = buildDiagram({steps: [], stepsTruncated: false, capabilities: {}, totalRuns: undefined, totalAttempts: undefined});
    expect(empty.lanes).toHaveLength(2);
    expect(empty.gates).toHaveLength(0);
  });

  it('groups capabilities and policies without inventing anything', () => {
    expect(capabilityGroups({'L2-M03': [{capability: 'PDF', status: 'IMPLEMENTED'}]})).toEqual([{code: 'M03', title: 'Trích xuất', rows: [{name: 'PDF', status: 'IMPLEMENTED'}]}]);
    expect(capabilityGroups(undefined)).toEqual([]);
    expect(policiesInUse([{run_id: 'a', state: 'RUNNING', is_latest_attempt: true, policy_id: 'p', policy_version: '1'}, {run_id: 'b', state: 'RUNNING', is_latest_attempt: true, policy_id: 'p', policy_version: '1'}, {run_id: 'c', state: 'X', is_latest_attempt: true}])).toEqual([{id: 'p', version: '1', runs: 2}]);
  });
});
