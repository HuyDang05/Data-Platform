import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {PipelinePage} from './PipelinePage';
import {aggregateModule, buildDiagram, capabilityGroups, laneOfRun, policiesInUse, runModuleCounts, stateText, type ModuleCounts, type PipelineRun} from './overview.model';

const RUN = '01a1e29f-4d87-77e6-96c6-af3dab1a4b34';
const counts = (patch: Partial<ModuleCounts>): ModuleCounts => ({total: 0, succeeded: 0, running: 0, queued: 0, failed: 0, skipped: 0, manual: 0, ...patch});
// Whole-run counts from the gateway: the document run has 120 assets, far more than one page of steps.
const RECORD_RUN: PipelineRun = {
  run_id: 'rec', state: 'RUNNING', is_latest_attempt: true, source_display_name: 'MongoDB', policy_id: 'thesis-m01-m08-v1', policy_version: '1',
  module_progress: {'L2-M02': counts({total: 10, succeeded: 10}), 'L2-M04': counts({total: 10, succeeded: 10}), 'L2-M05': counts({total: 10, succeeded: 10, manual: 10})},
};
const DOCUMENT_RUN: PipelineRun = {
  run_id: RUN, state: 'RUNNING', is_latest_attempt: true, source_display_name: 'Google Drive', policy_id: 'thesis-m01-m08-v1', policy_version: '1', attempt_number: 3,
  module_progress: {
    'L2-M03': counts({total: 120, succeeded: 120}), 'L2-M04': counts({total: 120, succeeded: 71, running: 1}),
    'L2-M05': counts({total: 120, manual: 120}), 'L2-M07': counts({total: 120, manual: 120}),
  },
};
const MODULES = Object.fromEntries(['L2-M01', 'L2-M02', 'L2-M03', 'L2-M04', 'L2-M05', 'L2-M06', 'L2-M07', 'L2-M08'].map(id => [id, {
  module_id: id, implementation_status: 'IMPLEMENTED', production_status: 'PENDING_LIVE_EVIDENCE', runtime_status: id === 'L2-M07' ? 'NOT_CONFIGURED' : 'AVAILABLE', worker_ready: id !== 'L2-M07',
  blocking_reason: id === 'L2-M07' ? 'Thiếu profile embedding dense.' : null, required_action: id === 'L2-M07' ? 'Đặt EMBEDDING_PROFILE rồi khởi động lại worker.' : null,
}]));
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(overrides: Record<string, () => Response> = {}) {
  const table: Record<string, () => Response> = {
    '/layer2/overview': () => json({total_runs: 2, total_attempts: 5, running_runs: 1, failed_runs: 1, processed_assets: 130, normalized_outputs: 130, entity_outputs: 128, needs_review: 0, quarantined_assets: 3, attention: [{kind: 'FAILED_RUN', run_id: RUN, source_display_name: 'Google Drive', message: 'Attempt hiện hành đã kết thúc do lỗi.'}, {kind: 'QUARANTINED_ASSET', count: 3, message: 'Có nhánh asset đã được cách ly an toàn.'}]}),
    '/layer2/capabilities': () => json({module_statuses: MODULES, modules: {'L2-M02': [{provider: 'MongoDB', status: 'IMPLEMENTED'}, {provider: 'PostgreSQL', status: 'PLANNED_NOT_IMPLEMENTED'}], 'L2-M03': [{capability: 'PDF', status: 'IMPLEMENTED'}, {capability: 'OCR', status: 'PLANNED_NOT_IMPLEMENTED'}]}}),
    '/layer2/runs': () => json({items: [DOCUMENT_RUN, RECORD_RUN, {run_id: 'old', state: 'FAILED', is_latest_attempt: false}]}),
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

describe('[TC-UI-001][FR-15] Pipeline overview page', () => {
  it('draws both lanes from whole-run counts, KPIs, gates and the module table', async () => {
    renderPage();
    const diagram = await screen.findByRole('region', {name: 'Pipeline diagram'});
    expect(await within(diagram).findByText('Records (MongoDB)')).toBeInTheDocument();
    expect(within(diagram).getByText('Documents (Google Drive)')).toBeInTheDocument();
    expect(within(diagram).getByText('71/120 steps')).toBeInTheDocument();
    expect(within(diagram).getAllByText('Running')).toHaveLength(1);
    expect(within(diagram).getByRole('link', {name: 'Orchestration'})).toHaveTextContent('2 runs');
    expect(await within(diagram).findAllByRole('button', {name: /Opened manually/})).toHaveLength(3);
    expect(await screen.findByText('Processing runs')).toBeInTheDocument();
    expect(screen.getByText('130')).toBeInTheDocument();
    const table = screen.getByRole('region', {name: 'Stage status'});
    expect(within(table).getByText('Entity resolution')).toBeInTheDocument();
    expect(within(table).getByText('Quality review')).toBeInTheDocument();
  });

  it('expands blocking_reason and required_action only for a blocked module', async () => {
    renderPage();
    const table = await screen.findByRole('region', {name: 'Stage status'});
    expect(within(table).queryByText('blocking_reason')).toBeNull();
    fireEvent.click(await within(table).findByRole('button', {name: /Chunking/}));
    expect(within(table).getByText('Thiếu profile embedding dense.')).toBeInTheDocument();
    expect(within(table).getByText(/EMBEDDING_PROFILE/)).toBeInTheDocument();
  });

  it('lists route capabilities, the policy in use and attention items from the backend', async () => {
    renderPage();
    const caps = await screen.findByRole('complementary', {name: 'Supported data kinds'});
    expect(await within(caps).findByText('mongodb')).toBeInTheDocument();
    const attention = screen.getByRole('region', {name: 'Needs attention'});
    expect(within(attention).getAllByRole('link', {name: 'View'})[0]).toHaveAttribute('href', `/pipeline/runs/${RUN}`);
    expect(within(attention).getByText(/processing run failed/)).toBeInTheDocument();
  });

  it('shows the Layer 2 runtime-off state with the start command', async () => {
    renderPage({'/layer2/overview': () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE'}, 503), '/layer2/capabilities': () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE'}, 503)});
    expect(await screen.findByText('Data processing is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
    expect(screen.getByText('python src/scripts/dev_management.py')).toBeInTheDocument();
    expect(screen.queryByRole('region', {name: 'Pipeline diagram'})).toBeNull();
  });
});

describe('pipeline model', () => {
  it('aggregates module counts into a node state', () => {
    expect(aggregateModule(counts({total: 2, succeeded: 1, running: 1}), undefined)).toMatchObject({state: 'RUNNING', text: '1/2 steps', running: true});
    // A dispatched step waits for a free worker: queued, not running.
    expect(aggregateModule(counts({total: 2, succeeded: 1, queued: 1}), undefined)).toMatchObject({state: 'QUEUED', running: false});
    expect(stateText('QUEUED')).toBe('Queued');
    expect(aggregateModule(counts({total: 2, succeeded: 1, failed: 1, running: 1}), undefined).state).toBe('FAILED');
    expect(aggregateModule(counts({total: 1}), {runtime_status: 'NOT_CONFIGURED'}).state).toBe('NOT_CONFIGURED');
    expect(aggregateModule(counts({}), {runtime_status: 'DISABLED'})).toMatchObject({state: 'DISABLED', text: '—', dim: true});
    expect(aggregateModule(counts({total: 10, skipped: 10}), undefined)).toMatchObject({state: 'SKIPPED', dim: true});
    expect(aggregateModule(counts({total: 3, succeeded: 2, skipped: 1}), undefined).state).toBe('SUCCEEDED');
  });

  it('reads lanes and counts from the run, with a fallback for a gateway without state counts', () => {
    expect(laneOfRun(RECORD_RUN)).toBe('records');
    expect(laneOfRun(DOCUMENT_RUN)).toBe('documents');
    expect(runModuleCounts(DOCUMENT_RUN, 'L2-M04')).toMatchObject({running: 1, succeeded: 71});
    const legacy: PipelineRun = {run_id: 'x', state: 'RUNNING', is_latest_attempt: true, current_modules: ['L2-M04'], module_progress: {'L2-M04': {total: 5, succeeded: 2}}};
    expect(runModuleCounts(legacy, 'L2-M04')).toMatchObject({running: 1, queued: 0});
  });

  it('places MANUAL gates before the manual modules of each lane and shows both lanes when no run exists', () => {
    const diagram = buildDiagram({runs: [RECORD_RUN, DOCUMENT_RUN], capabilities: {}, totalRuns: 2, totalAttempts: 5});
    expect(diagram.gates.map(gate => gate.id).sort()).toEqual(['documents-M05', 'documents-M07', 'records-M05']);
    expect(diagram.nodes.find(node => node.id === 'documents-M04')).toMatchObject({state: 'RUNNING', steps: '71/120 steps'});
    const empty = buildDiagram({runs: [], capabilities: {}, totalRuns: undefined, totalAttempts: undefined});
    expect(empty.lanes).toHaveLength(2);
    expect(empty.gates).toHaveLength(0);
  });

  it('groups capabilities and policies without inventing anything', () => {
    expect(capabilityGroups({'L2-M03': [{capability: 'PDF', status: 'IMPLEMENTED'}]})).toEqual([{code: 'M03', title: 'Documents', rows: [{name: 'PDF', status: 'IMPLEMENTED'}]}]);
    expect(capabilityGroups(undefined)).toEqual([]);
    expect(policiesInUse([{run_id: 'a', state: 'RUNNING', is_latest_attempt: true, policy_id: 'p', policy_version: '1'}, {run_id: 'b', state: 'RUNNING', is_latest_attempt: true, policy_id: 'p', policy_version: '1'}, {run_id: 'c', state: 'X', is_latest_attempt: true}])).toEqual([{id: 'p', version: '1', runs: 2}]);
  });
});
