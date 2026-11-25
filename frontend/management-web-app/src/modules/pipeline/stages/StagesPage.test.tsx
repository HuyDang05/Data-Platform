import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {StagesPage} from './StagesPage';
import {distribution, m08PhaseIndex, minimumSelection, progressOf, snapshotOf, stageMeta, tableOf, type StageReadiness, type StageProgress} from './stagesModel';

const RUN_A = '91c0e2d4-7b3a-4f6e-8a15-c20d9be4f7a3';
const RUN_B = '7e1b94c0-a2d3-4f58-b6c1-e903d7a25f84';
const RUN_C = 'd2f60b83-a1c9-4e57-b0d3-e8a4c71f5b09';
const item = (run_id: string, name: string, ready: boolean, over: object = {}) => ({run_id, source_id: `s-${name}`, source_display_name: name, run_state: 'SUCCEEDED', ready, blocking_reason: ready ? null : 'L2-M05-NORMALIZATION-INCOMPLETE', m04_total: 10, m04_succeeded: ready ? 10 : 6, m04_failed: ready ? 0 : 1, m05_total: 10, m05_started: 0, m05_succeeded: 0, resumable: false, ...over});
const M05_READY = {items: [item(RUN_A, 'Mongo-Commerce', true), item(RUN_B, 'Drive-CSKH', true), item(RUN_C, 'SharePoint', false)], minimum_sources: 2, ready_sources: 2};
const IDLE_PROGRESS = {state: 'NOT_STARTED', percent: 0, steps: {steps: 0, succeeded: 0, running: 0, queued: 0, failed: 0}, totals: {}, runs: []};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, () => Response> = {}) {
  const posts: {url: string; body: unknown}[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = String(input).split('?')[0] ?? '';
    if ((init?.method ?? 'GET') === 'POST') { posts.push({url, body: init?.body ? JSON.parse(String(init.body)) : null}); return json({run_ids: [], outcome: 'DISPATCHED', dispatched_steps: 4}, 202); }
    const table: Record<string, () => Response> = {
      '/entity-resolution/readiness': () => json(M05_READY),
      '/entity-resolution/progress': () => json(IDLE_PROGRESS),
      '/semantic-enrichment/readiness': () => json({available: true, mode: 'RULE_ONLY', model: {status: 'KEY_MISSING', mode: 'RULE_ONLY'}, items: [], ready_sources: 0, bindings: []}),
      '/semantic-enrichment/progress': () => json(IDLE_PROGRESS),
      '/chunking-embedding/readiness': () => json({available: true, items: [], ready_sources: 0, policy: null, profiles: null}),
      '/chunking-embedding/progress': () => json(IDLE_PROGRESS),
      '/quality-review/readiness': () => json({available: true, ready_runs: 0, items: [], bundle: null}),
      '/layer2/capabilities': () => json({module_statuses: {}, reason_messages_vi: {'L2-M05-NORMALIZATION-INCOMPLETE': 'M04 chưa hoàn tất: còn asset chưa chuẩn hóa.'}}),
      ...over,
    };
    const key = Object.keys(table).find(path => url.endsWith(path));
    return key ? table[key]!() : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/pipeline/stages', element: <StagesPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/pipeline/stages']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return posts;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Stages page', () => {
  it('lists the four stages, locks the later ones and explains blocked runs with the backend reason message', async () => {
    renderPage();
    const tabs = await screen.findByRole('tablist', {name: 'Giai đoạn'});
    expect(within(tabs).getAllByRole('tab')).toHaveLength(4);
    expect(await screen.findByText('Mongo-Commerce')).toBeInTheDocument();
    expect(screen.getByText('M04 chưa hoàn tất: còn asset chưa chuẩn hóa.')).toBeInTheDocument();
    expect(screen.getByRole('checkbox', {name: 'Chọn SharePoint'})).toBeDisabled();
    expect(within(tabs).getAllByText('Bị khóa').length).toBeGreaterThan(0);
    fireEvent.click(within(tabs).getByRole('tab', {name: /Làm giàu ngữ nghĩaM06/}));
    expect(screen.getByText(/Giai đoạn này đang bị khóa/)).toBeInTheDocument();
    expect(screen.getByRole('button', {name: /Bắt đầu M06/})).toBeDisabled();
  });

  it('requires two ready sources for M05, confirms, then posts the selected run ids', async () => {
    const posts = renderPage();
    const start = await screen.findByRole('button', {name: /Bắt đầu Entity Resolution \(0 nguồn\)/});
    expect(start).toBeDisabled();
    expect(screen.getByText(/Chọn ít nhất 2 nguồn sẵn sàng/)).toBeInTheDocument();
    fireEvent.click(await screen.findByRole('checkbox', {name: 'Chọn Mongo-Commerce'}));
    expect(screen.getByRole('button', {name: /\(1 nguồn\)/})).toBeDisabled();
    fireEvent.click(screen.getByRole('checkbox', {name: 'Chọn Drive-CSKH'}));
    fireEvent.click(screen.getByRole('button', {name: /\(2 nguồn\)/}));
    const dialog = await screen.findByRole('alertdialog');
    expect(within(dialog).getByText(/Mongo-Commerce/)).toBeInTheDocument();
    fireEvent.click(within(document.body).getByRole('button', {name: 'Bắt đầu'}));
    await waitFor(() => expect(posts).toHaveLength(1));
    expect(posts[0]).toEqual({url: expect.stringContaining('/entity-resolution/actions/start'), body: {run_ids: [RUN_A, RUN_B]}});
    expect(await screen.findByText(/Đã gửi lệnh · M05 · 2 run · DISPATCHED/)).toBeInTheDocument();
  });

  it('shows live M05 progress with totals, a failed run and the locked later stages unlocked', async () => {
    renderPage({
      '/entity-resolution/progress': () => json({state: 'RUNNING_WITH_FAILURES', percent: 34, steps: {steps: 130, succeeded: 44, running: 4, queued: 80, failed: 2}, totals: {members: 130, entities: 118}, estimate: {remaining_seconds: 125, records_per_minute: 900},
        runs: [{run_id: RUN_B, source_display_name: 'Drive-CSKH', percent: 40, running_steps: [{asset_display_name: 'CS-431_doi-tra.pdf', state: 'RUNNING'}], failed_steps: [{asset_display_name: 'x.pdf', state: 'FAILED', error_code: 'L2-M05-NORMALIZATION-INCOMPLETE', error_message: 'Dữ liệu chuẩn hóa chưa hoàn tất.'}], steps: []}]}),
    });
    const progress = await screen.findByRole('region', {name: 'Tiến độ trực tiếp'});
    expect(await within(progress).findByText('RUNNING_WITH_FAILURES')).toBeInTheDocument();
    expect(within(progress).getByText('~2:05')).toBeInTheDocument();
    expect(within(progress).getByText('130')).toBeInTheDocument();
    expect(within(progress).getByText('M05 · CS-431_doi-tra.pdf')).toBeInTheDocument();
    expect(within(progress).getByRole('alert')).toHaveTextContent('L2-M05-NORMALIZATION-INCOMPLETE');
    expect(screen.getByRole('button', {name: /Đang chạy… 34%/})).toBeDisabled();
  });

  it('renders the M07 profiles and build-index button, and the M08 bundle, phases and quality gate', async () => {
    renderPage({
      '/chunking-embedding/readiness': () => json({available: true, ready_sources: 1, items: [{run_id: RUN_B, source_display_name: 'Drive-CSKH', run_state: 'SUCCEEDED', ready: true, documents: 120, m06_total: 120, m06_succeeded: 120, m07_total: 120, m07_succeeded: 0, start_mode: 'OPEN_GATE'}],
        policy: {policy_id: 'thesis-chunking', version: 1, checksum: 'x', input_mode: 'SEMANTIC_TEXT', asset_scope: 'DOCUMENTS_ONLY', chunk: {min_tokens: 120, target_tokens: 320, hard_max_tokens: 512, overlap_tokens: 48}, tokenizer: 'vi-unicode-v2', masking: ['PII_MASK_V1']},
        profiles: {lexical: {execution_kind: 'LOCAL_CPU', tokenizer: 'vi-unicode-v2', ready: true}, dense: {ready: false, reason: 'Thiếu model BAAI/bge-m3 trong tiến trình worker.', dimension: 1024, device: 'cpu', dtype: 'float32', loaded: false}}}),
      '/chunking-embedding/progress': () => json({state: 'SUCCEEDED', percent: 100, steps: {steps: 2, succeeded: 2, running: 0, queued: 0, failed: 0}, totals: {chunks: 3860}, embedding_sets: {SPARSE_BM25: {vector_count: 3860, dimension: 0, sealed_at: '2026-11-24T10:58:12Z'}}, runs: []}),
      '/quality-review/readiness': () => json({available: true, ready_runs: 1, bundle: {bundle_id: 'qr-bundle-thesis-v1', checksum: 'b'.repeat(32), rules: new Array(18).fill({}), thresholds: {fail_below_bp: 8000, pass_from_bp: 9500}},
        items: [{run_id: RUN_B, source_display_name: 'Drive-CSKH', run_state: 'SUCCEEDED', ready: true, unit_kind: 'DOCUMENTS', documents: 120, inputs: {'L2-M04': {total: 120, succeeded: 120}}, m08_state: 'NOT_STARTED', start_mode: 'OPEN_GATE',
          evaluation: {gate: 'REVIEW_REQUIRED', content_score_bp: 9140}, progress: {state: 'RUNNING', phase: 'READ_M05', percent: 58, elapsed_seconds: 30}}]}),
    });
    fireEvent.click(await screen.findByRole('tab', {name: /Chunking & EmbeddingM07/}));
    expect(await screen.findByText('thesis-chunking@1')).toBeInTheDocument();
    expect(screen.getByText('Thiếu model BAAI/bge-m3 trong tiến trình worker.')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: /Xây chỉ mục/})).toBeEnabled();
    expect(screen.getByText('SPARSE_BM25')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('tab', {name: /Kiểm định chất lượngM08/}));
    expect(await screen.findByText('qr-bundle-thesis-v1')).toBeInTheDocument();
    expect(screen.getByText('fail_below 80,00%')).toBeInTheDocument();
    expect(screen.getByText(/4\/9 pha/)).toBeInTheDocument();
    expect(screen.getAllByText(/REVIEW_REQUIRED/).length).toBeGreaterThan(0);
    expect(screen.getByRole('link', {name: /Xem báo cáo/})).toHaveAttribute('href', '/quality');
  });

  it('shows RULE_ONLY when the M06 model key is missing and the not-configured state for an off stage', async () => {
    renderPage({'/chunking-embedding/readiness': () => json({code: 'LAYER2_RUNTIME_UNAVAILABLE'}, 503)});
    fireEvent.click(await screen.findByRole('tab', {name: /Làm giàu ngữ nghĩaM06/}));
    expect(await screen.findByText(/M06 chạy/)).toHaveTextContent('RULE_ONLY');
    fireEvent.click(screen.getByRole('tab', {name: /Chunking & EmbeddingM07/}));
    expect(await screen.findByText(/M07 chưa được bật trong tiến trình hiện tại/, {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('stages model', () => {
  const readiness = (items: object[]) => ({items, bindings: [], minimum_sources: 2}) as unknown as StageReadiness;
  it('builds tables, selection minimum and tab states', () => {
    const table = tableOf('m05', M05_READY as unknown as StageReadiness, {'L2-M05-NORMALIZATION-INCOMPLETE': 'đã dịch'});
    expect(table.heads[1]).toBe('M04 xong/tổng');
    expect(table.rows.map(row => [row.ready, row.reason])).toEqual([[true, '—'], [true, '—'], [false, 'đã dịch']]);
    expect(minimumSelection('m05', undefined)).toBe(2);
    expect(minimumSelection('m07', undefined)).toBe(1);
    const first = snapshotOf(stageMeta('m05'), null, progressOf('m05', {state: 'SUCCEEDED', percent: 100, steps: {steps: 2, succeeded: 2, running: 0, queued: 0, failed: 0}} as unknown as StageProgress, undefined), readiness([]), false);
    expect(first.state).toBe('DONE');
    expect(snapshotOf(stageMeta('m06'), {...first, state: 'IDLE'}, null, readiness([]), false).state).toBe('LOCKED');
    expect(snapshotOf(stageMeta('m06'), first, null, readiness([{run_id: 'a', ready: true}]), false).state).toBe('READY');
    expect(snapshotOf(stageMeta('m07'), first, null, undefined, true).state).toBe('OFF');
  });

  it('derives M08 progress and phase index from the readiness items', () => {
    const data = readiness([{run_id: 'a', ready: true, progress: {state: 'RUNNING', phase: 'READ_M05', percent: 58, elapsed_seconds: 10}}, {run_id: 'b', ready: true, progress: {state: 'SUCCEEDED', phase: 'PUBLISH', percent: 100, elapsed_seconds: 20}}]);
    expect(progressOf('m08', undefined, data)).toMatchObject({state: 'RUNNING', percent: 79, counts: {steps: 2, succeeded: 1, running: 1}});
    expect(m08PhaseIndex(data)).toBe(4);
    expect(m08PhaseIndex(readiness([]))).toBeNull();
    expect(distribution({A: 10, B: 5, C: 0})).toEqual([{key: 'A', n: 10, width: 100}, {key: 'B', n: 5, width: 50}]);
  });
});
