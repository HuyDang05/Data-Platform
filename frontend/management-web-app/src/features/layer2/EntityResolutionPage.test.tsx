import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {render, screen} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {describe, expect, it, vi} from 'vitest';
import * as management from '../../api/management';
import {Layer2EntityResolutionPage} from './EntityResolutionPage';

vi.mock('../../api/management', () => ({
  evaluateEntityResolutionPolicy: vi.fn(),
  getEntityResolutionCollection: vi.fn(),
  getEntityResolutionProgress: vi.fn(),
  getEntityResolutionReadiness: vi.fn(),
  promoteEntityResolutionSegment: vi.fn(),
  startEntityResolution: vi.fn(),
}));

const counts = (steps: number, succeeded: number, running: number, queued: number, failed = 0) => ({steps, succeeded, running, queued, failed});

const notStarted: management.EntityResolutionProgress = {
  state: 'NOT_STARTED', percent: 0, steps: counts(0, 0, 0, 0), workload_total: 0, workload_done: 0,
  totals: {members: null, entities: null, candidates: null, decisions: null, review_requirements: null, relations: null},
  out_of_scope: {}, purged_blocks: {}, estimate: {observed_seconds: 0, remaining_seconds: null}, runs: [],
};

function step(name: string, state: string, workload: number, members: number | null, outOfScope: Record<string, number> = {}): management.EntityResolutionProgressStep {
  return {
    step_run_id: name, asset_id: name, asset_display_name: name, state, attempt: 1, workload_outputs: workload,
    members, out_of_scope: outOfScope, error_code: null, error_message: null,
  };
}

const running: management.EntityResolutionProgress = {
  state: 'RUNNING', percent: 53.5, steps: counts(130, 121, 1, 8), workload_total: 57480, workload_done: 4120,
  totals: {members: 4120, entities: 3620, candidates: 900, decisions: 900, review_requirements: 12, relations: 84},
  out_of_scope: {ORDER_FACT_JOINED_BY_EXACT_ORDER_KEY: 24000}, purged_blocks: {},
  estimate: {remaining_seconds: 1500, partial: false, unknown_sources: []},
  runs: [
    {
      run_id: 'pdf', source_id: 'pdf', source_display_name: 'File-Unstructured', summary: counts(120, 120, 0, 0),
      workload_total: 120, workload_done: 120, members: 486, percent: 100, running_steps: [], failed_steps: [],
      steps: [step('QH-DOC-0001.pdf', 'SUCCEEDED', 1, 5)],
    },
    {
      run_id: 'mongo', source_id: 'mongo', source_display_name: 'NoSQL-MongoDB', summary: counts(10, 1, 1, 8),
      workload_total: 57360, workload_done: 4000, members: 3634, percent: 7,
      running_steps: [step('commerce.orders', 'RUNNING', 7500, null)], failed_steps: [],
      steps: [
        step('commerce.orders', 'RUNNING', 7500, null),
        step('commerce.order_events', 'SUCCEEDED', 24000, 0, {ORDER_FACT_JOINED_BY_EXACT_ORDER_KEY: 24000}),
      ],
    },
  ],
};

function renderPage() {
  const client = new QueryClient({defaultOptions: {queries: {retry: false}}});
  render(<AntApp><QueryClientProvider client={client}><MemoryRouter><Layer2EntityResolutionPage /></MemoryRouter></QueryClientProvider></AntApp>);
}

describe('Layer2EntityResolutionPage', () => {
  it('shows governed M05 metadata and keeps review actions read-only', async () => {
    vi.mocked(management.getEntityResolutionCollection).mockImplementation(async collection => ({
      items: collection === 'policies' ? [{identity: 'policy-safe-1', state: 'REVIEW_ONLY'}] : [],
      next_cursor: null,
    }));
    vi.mocked(management.getEntityResolutionReadiness).mockResolvedValue({items: [], minimum_sources: 2, ready_sources: 0});
    vi.mocked(management.getEntityResolutionProgress).mockResolvedValue(notStarted);

    renderPage();

    expect(await screen.findByText('policy-safe-1')).toBeInTheDocument();
    expect(screen.getByText('Entity resolution')).toBeInTheDocument();
    expect(screen.getByText('Đang chờ quy trình review của M08')).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Approve'})).not.toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Reject'})).not.toBeInTheDocument();
  });

  it('reports live M05 progress per source with counts, remaining time and out-of-scope reasons', async () => {
    vi.mocked(management.getEntityResolutionCollection).mockResolvedValue({items: [], next_cursor: null});
    vi.mocked(management.getEntityResolutionReadiness).mockResolvedValue({items: [], minimum_sources: 2, ready_sources: 0});
    vi.mocked(management.getEntityResolutionProgress).mockResolvedValue(running);

    renderPage();

    expect(await screen.findByText('121/130 bước hoàn tất')).toBeInTheDocument();
    expect(screen.getByText('Đang chạy')).toBeInTheDocument();
    expect(screen.getByText('Ước tính còn khoảng 25 phút')).toBeInTheDocument();
    expect(screen.getByText(/1\/10 bước · 4\.000\/57\.360 bản ghi M04/)).toBeInTheDocument();
    expect(screen.getAllByText('commerce.orders').length).toBeGreaterThan(0);
    expect(screen.getByText(/Dữ liệu giao dịch của đơn hàng.*24\.000 bản ghi/)).toBeInTheDocument();
    expect(screen.getByText('3.620')).toBeInTheDocument();
  });

  it('never reports a resumed cohort as complete while steps have not started', async () => {
    vi.mocked(management.getEntityResolutionCollection).mockResolvedValue({items: [], next_cursor: null});
    vi.mocked(management.getEntityResolutionReadiness).mockResolvedValue({items: [], minimum_sources: 2, ready_sources: 0});
    vi.mocked(management.getEntityResolutionProgress).mockResolvedValue({
      ...running,
      state: 'WAITING_FOR_START', percent: 43,
      steps: {steps: 130, succeeded: 56, running: 0, queued: 0, not_started: 74, failed: 0},
      runs: [{...running.runs[0]!, summary: {steps: 120, succeeded: 49, running: 0, queued: 0, not_started: 71, failed: 0}, percent: 40.8, workload_done: 49}],
    });

    renderPage();

    expect(await screen.findByText('56/130 bước hoàn tất')).toBeInTheDocument();
    expect(screen.getByText('Chờ mở lại M05')).toBeInTheDocument();
    expect(screen.getByText(/71 bước chưa bắt đầu/)).toBeInTheDocument();
    expect(screen.queryByText('Hoàn tất')).not.toBeInTheDocument();
  });

  it('estimates per source and never extrapolates a queued source from another source rate', async () => {
    vi.mocked(management.getEntityResolutionCollection).mockResolvedValue({items: [], next_cursor: null});
    vi.mocked(management.getEntityResolutionReadiness).mockResolvedValue({items: [], minimum_sources: 2, ready_sources: 0});
    vi.mocked(management.getEntityResolutionProgress).mockResolvedValue({
      ...running,
      estimate: {remaining_seconds: 540, partial: true, unknown_sources: ['NoSQL-MongoDB']},
      runs: [
        {...running.runs[0]!, summary: {steps: 120, succeeded: 76, running: 1, queued: 43, failed: 0}, percent: 63.3, estimate: {remaining_seconds: 540}},
        {...running.runs[1]!, summary: {steps: 10, succeeded: 7, running: 0, queued: 3, failed: 0}, running_steps: [], estimate: {remaining_seconds: null, queued_behind_other_sources: true}},
      ],
    });

    renderPage();

    expect(await screen.findByText('Ước tính còn ít nhất 9 phút (chưa đo được tốc độ: NoSQL-MongoDB)')).toBeInTheDocument();
    expect(screen.getByText(/đang xếp hàng sau nguồn khác/)).toBeInTheDocument();
    expect(screen.getByText(/còn khoảng 9 phút/)).toBeInTheDocument();
  });
});
