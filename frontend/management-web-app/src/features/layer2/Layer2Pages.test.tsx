import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {cleanup, fireEvent, render, screen, waitFor} from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import axe from 'axe-core';
import type {ReactNode} from 'react';
import {MemoryRouter, Route, Routes} from 'react-router-dom';
import {afterEach, describe, expect, it, vi} from 'vitest';

import * as management from '../../api/management';
import type {Layer2Artifact, Layer2Asset, Layer2Run, Layer2Step} from './model';
import {Layer2EntitiesPage, Layer2OverviewPage, Layer2RunDetailPage, Layer2RunListPage} from './Layer2Pages';

vi.mock('../../api/management', () => ({
  controlLayer2Run: vi.fn(), deleteLayer2Process: vi.fn(), getLayer2Entities: vi.fn(), getLayer2Overview: vi.fn(),
  getLayer2Capabilities: vi.fn(),
  getLayer2Run: vi.fn(), getLayer2RunAssets: vi.fn(), getLayer2RunOutputs: vi.fn(),
  getLayer2Runs: vi.fn(), getLayer2RunSteps: vi.fn(),
}));

function renderPage(page: ReactNode, initialEntry = '/layer2') {
  const client = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(<AntApp><QueryClientProvider client={client}><MemoryRouter initialEntries={[initialEntry]}>{page}</MemoryRouter></QueryClientProvider></AntApp>);
}

const baseRun: Layer2Run = {
  run_id: 'run-current-000000', root_run_id: 'root-1', replay_of_run_id: 'run-old-000000',
  correlation_id: 'correlation-1', state: 'SUCCEEDED', completion_label: 'Hoàn thành phạm vi M01–M05',
  revision: 4, source_id: 'source-1', source_display_name: 'Kho bán hàng', manifest_id: 'manifest-1',
  manifest_version: 2, policy_id: 'default', policy_version: '1.0', deadline_at: '2026-10-31T10:00:00Z',
  step_counts: {SUCCEEDED: 3, SKIPPED: 2}, current_modules: [], asset_count: 1,
  normalized_outputs: 1, entity_outputs: 1, completed_assets: 1, failed_assets: 0,
  in_progress_assets: 0, module_progress: {
    'L2-M02': {total: 1, succeeded: 1}, 'L2-M03': {total: 0, succeeded: 0},
    'L2-M04': {total: 1, succeeded: 1}, 'L2-M05': {total: 1, succeeded: 1},
  }, needs_review: 0, attempt_number: 2, attempt_count: 2,
  is_latest_attempt: true, is_historical: false, latest_run_id: 'run-current-000000', latest_state: 'SUCCEEDED',
  partial_output_count: 2, cancellation_context: null, started_at: null, updated_at: null,
  finished_at: null, duration_seconds: null,
};

const artifact: Layer2Artifact = {
  schema_version: '1.0', artifact_id: 'artifact-m05-000000', artifact_kind: 'ENTITY_RESOLUTION_BATCH',
  artifact_version: 1, checksum_sha256: 'a'.repeat(64), run_id: baseRun.run_id, manifest_id: 'manifest-1',
  manifest_version: 2, asset_id: 'asset-1', asset_display_name: 'sales.customers', step_run_id: 'step-m05',
  module_owner: 'L2-M05', upstream_artifact_ids: ['artifact-m04'], item_count: 1, history_status: 'CURRENT',
  decision_summary: {AUTO_LINK: 0, NEEDS_REVIEW: 0, NO_LINK: 0, hard_conflicts: 0, decision_count: 0},
  resolution: {mode: 'CONSERVATIVE_SINGLETON', auto_link_enabled: false, snapshots: [{entity_id: 'ent-1'}], decisions: []},
};

const steps: Layer2Step[] = [
  {step_run_id: 'step-m02', node_key: 'asset-1:read', asset_id: 'asset-1', asset_display_name: 'sales.customers', module_owner: 'L2-M02', operation: 'INGEST_RECORDS', activation_mode: 'ALWAYS', pipeline_order: 10, state: 'SUCCEEDED', attempt: 1, output_count: 0, outputs: [], dependency_node_keys: [], safe_error_code: null, safe_error_message: null, started_at: null, finished_at: null, duration_seconds: null},
  {step_run_id: 'step-m04', node_key: 'asset-1:normalize', asset_id: 'asset-1', asset_display_name: 'sales.customers', module_owner: 'L2-M04', operation: 'NORMALIZE_DATA', activation_mode: 'ALWAYS', pipeline_order: 20, state: 'SUCCEEDED', attempt: 1, output_count: 0, outputs: [], dependency_node_keys: ['asset-1:read'], safe_error_code: null, safe_error_message: null, started_at: null, finished_at: null, duration_seconds: null},
  {step_run_id: 'step-m05', node_key: 'asset-1:entities', asset_id: 'asset-1', asset_display_name: 'sales.customers', module_owner: 'L2-M05', operation: 'RESOLVE_ENTITIES', activation_mode: 'CONDITIONAL', pipeline_order: 30, state: 'SUCCEEDED', attempt: 1, output_count: 1, outputs: [artifact], dependency_node_keys: ['asset-1:normalize'], safe_error_code: null, safe_error_message: null, started_at: null, finished_at: null, duration_seconds: null},
];

const asset: Layer2Asset = {
  asset_id: 'asset-1', display_name: 'sales.customers', provider_asset_id: 'sales.customers',
  safe_provider_path: 'sales.customers', source_display_name: 'Kho bán hàng', data_kind: 'MONGODB_DOCUMENTS',
  mime_type: null, provider_version: 'provider-version-1', checksum: null, size: null, route: 'L2-M02',
  route_label: 'MongoDB → M02', branch_status: 'SUCCEEDED', current_or_failed_module: null,
  step_states: {'L2-M02': 'SUCCEEDED', 'L2-M04': 'SUCCEEDED', 'L2-M05': 'SUCCEEDED'}, step_summary: [],
  output_count: 1, normalized_output_count: 0, entity_output_count: 1,
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('Layer 2 management pages', () => {
  it('renders current operator metrics and honest module readiness', async () => {
    vi.mocked(management.getLayer2Overview).mockResolvedValue({
      total_runs: 2, total_attempts: 4, running_runs: 1, failed_runs: 0, completed_m01_m05_runs: 1,
      processed_assets: 4, normalized_outputs: 4, entity_outputs: 1, needs_review: 0, quarantined_assets: 0,
      attention: [], runtime: {'L2-M01': 'AVAILABLE', 'L2-M03': 'NOT_CONFIGURED', 'L2-M08': 'NOT_CONFIGURED'},
      completion_label: 'Hoàn thành phạm vi M01–M05',
    });
    vi.mocked(management.getLayer2Capabilities).mockResolvedValue({
      status_schema_version: '2.0',
      module_statuses: Object.fromEntries(Array.from({length: 8}, (_, index) => {
        const module = `L2-M${String(index + 1).padStart(2, '0')}`;
        const ready = module === 'L2-M01';
        return [module, {module_id: module, display_name: module, implementation_status: 'IMPLEMENTED', runtime_status: ready ? 'AVAILABLE' : 'NOT_CONFIGURED', configured: ready, worker_ready: ready, verification_status: 'LOCAL_AUTOMATED_VERIFIED', production_status: 'PENDING_LIVE_EVIDENCE', blocking_reason: ready ? null : 'RUNTIME_NOT_CONFIGURED', required_action: null}];
      })),
      status_legend: {},
      modules: {
        'L2-M01': {implemented: true, configured: true, worker_ready: true},
        'L2-M03': {implemented: true, configured: false, worker_ready: false, blocking_reason: 'NOT_REGISTERED'},
        'L2-M08': {implemented: true, configured: false, worker_ready: false, blocking_reason: 'QUALITY_RUNTIME_NOT_CONFIGURED'},
      },
      reason_messages_vi: {},
    });
    renderPage(<Layer2OverviewPage />);
    expect(await screen.findByText('Tổng quan xử lý dữ liệu')).toBeInTheDocument();
    expect(screen.getAllByText('Runtime: Chưa cấu hình').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Code: Đã triển khai')).toHaveLength(8);
    expect(screen.getAllByText('Worker chưa sẵn sàng').length).toBeGreaterThan(0);
    expect(screen.getByText('Không có workflow hiện hành cần chú ý')).toBeInTheDocument();
  });

  it('groups replay attempts and hides history until requested', async () => {
    const oldRun = {...baseRun, run_id: 'run-old-000000', replay_of_run_id: null, state: 'CANCELLED', attempt_number: 1, is_latest_attempt: false, is_historical: true, cancellation_context: 'REPLAY_SUPERSEDED'};
    vi.mocked(management.getLayer2Runs).mockResolvedValue({items: [oldRun, baseRun], next_cursor: null});
    renderPage(<Layer2RunListPage />, '/layer2/runs');
    expect(await screen.findByText('Kho bán hàng')).toBeInTheDocument();
    expect(screen.queryByText('Đã đóng để tạo lần chạy lại')).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('switch', {name: 'Hiển thị lịch sử replay'}));
    await userEvent.click(screen.getByRole('button', {name: /expand row/i}));
    expect(await screen.findByText('Đã đóng để tạo lần chạy lại')).toBeInTheDocument();
  });

  it('renders asset-grouped pipeline, contextual nulls and no raw JSON', async () => {
    vi.mocked(management.getLayer2Run).mockResolvedValue(baseRun);
    vi.mocked(management.getLayer2RunSteps).mockResolvedValue({items: steps, next_cursor: null});
    vi.mocked(management.getLayer2RunAssets).mockResolvedValue({items: [asset], next_cursor: null});
    vi.mocked(management.getLayer2RunOutputs).mockResolvedValue({items: [artifact], next_cursor: null});
    renderPage(<Routes><Route path="/layer2/runs/:runId" element={<Layer2RunDetailPage />} /></Routes>, `/layer2/runs/${baseRun.run_id}`);
    expect(await screen.findByText('Pipeline theo asset')).toBeInTheDocument();
    expect(screen.getAllByText('sales.customers').length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole('button', {name: /expand row/i}));
    expect((await screen.findAllByText('Đọc dữ liệu MongoDB')).length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole('tab', {name: 'Asset branches'}));
    expect((await screen.findAllByText('Không áp dụng')).length).toBeGreaterThan(0);
    expect(screen.getByText('Hoàn thành 1/1 asset · 0 đang xử lý · 0 lỗi/cách ly.')).toBeInTheDocument();
    expect(management.getLayer2RunOutputs).not.toHaveBeenCalled();
    expect(document.querySelector('pre')).not.toBeInTheDocument();
    expect(document.querySelector('.ant-progress-status-active')).not.toBeInTheDocument();
    expect(screen.queryByText('Có kết quả cần human review')).not.toBeInTheDocument();
  });

  it('offers only delete and restart, including on a historical attempt', async () => {
    const historical = {...baseRun, state: 'QUARANTINED', attempt_number: 2, is_latest_attempt: false, is_historical: true, latest_run_id: 'run-current-latest'};
    vi.mocked(management.getLayer2Run).mockResolvedValue(historical);
    vi.mocked(management.getLayer2RunSteps).mockResolvedValue({items: steps, next_cursor: null});
    vi.mocked(management.getLayer2RunAssets).mockResolvedValue({items: [asset], next_cursor: null});
    vi.mocked(management.controlLayer2Run).mockResolvedValue({run_id: 'run-fresh-000000', state: 'QUEUED', restart_mode: 'FROM_SCRATCH'});
    renderPage(<Routes><Route path="/layer2/runs/:runId" element={<Layer2RunDetailPage />} /></Routes>, `/layer2/runs/${historical.run_id}`);

    expect((await screen.findByText('Xóa process')).closest('button')).toBeEnabled();
    expect(screen.getByText('Chạy lại process').closest('button')).toBeEnabled();
    expect(screen.queryByText('Dừng run')).not.toBeInTheDocument();
    expect(screen.queryByText('Replay an toàn')).not.toBeInTheDocument();
    fireEvent.click(screen.getByText('Chạy lại process').closest('button')!);
    const restartButtons = await screen.findAllByText('Chạy lại process');
    fireEvent.click(restartButtons.at(-1)!.closest('button')!);

    await waitFor(() => expect(management.controlLayer2Run).toHaveBeenCalledWith(historical.run_id, 'restart'));
  });

  it('deletes the whole process from a detail page', async () => {
    vi.mocked(management.getLayer2Run).mockResolvedValue(baseRun);
    vi.mocked(management.getLayer2RunSteps).mockResolvedValue({items: steps, next_cursor: null});
    vi.mocked(management.getLayer2RunAssets).mockResolvedValue({items: [asset], next_cursor: null});
    vi.mocked(management.deleteLayer2Process).mockResolvedValue({root_run_id: baseRun.root_run_id, state: 'DELETED'});
    renderPage(<Routes><Route path="/layer2/runs/:runId" element={<Layer2RunDetailPage />} /><Route path="/layer2/runs" element={<div>Danh sách process</div>} /></Routes>, `/layer2/runs/${baseRun.run_id}`);
    fireEvent.click((await screen.findByText('Xóa process')).closest('button')!);
    const deleteButtons = await screen.findAllByText('Xóa process');
    fireEvent.click(deleteButtons.at(-1)!.closest('button')!);

    await waitFor(() => expect(management.deleteLayer2Process).toHaveBeenCalledWith(baseRun.run_id));
    expect(await screen.findByText('Danh sách process')).toBeInTheDocument();
  });

  it('shows exactly two process controls in the run list', async () => {
    const running = {...baseRun, state: 'RUNNING', attempt_number: 3};
    vi.mocked(management.getLayer2Runs).mockResolvedValue({items: [running], next_cursor: null});
    renderPage(<Layer2RunListPage />, '/layer2/runs');

    expect((await screen.findByText('Xóa process')).closest('button')).toBeEnabled();
    expect(screen.getByText('Chạy lại process').closest('button')).toBeEnabled();
    expect(screen.queryByText(/Dừng tất cả/)).not.toBeInTheDocument();
  });

  it('renders canonical entities without a synthetic unavailable decision', async () => {
    vi.mocked(management.getLayer2Entities).mockResolvedValue({items: [{projection_kind: 'CANONICAL_ENTITY', entity_id: 'ent-1', entity_type: 'CUSTOMER', entity_version: 1, linked_record_count: 1, source_display_name: 'Kho bán hàng', asset_display_name: 'sales.customers', history_status: 'CURRENT', run_id: baseRun.run_id}], next_cursor: null});
    renderPage(<Layer2EntitiesPage />, '/layer2/entities');
    expect(await screen.findByText('Entity Explorer')).toBeInTheDocument();
    expect(screen.queryByText('UNAVAILABLE')).not.toBeInTheDocument();
  });

  it('labels a fallback M05 artifact as a batch rather than an entity', async () => {
    vi.mocked(management.getLayer2Entities).mockResolvedValue({items: [{projection_kind: 'M05_BATCH', artifact_id: 'batch-1', source_display_name: 'Kho bán hàng', asset_display_name: 'sales.customers', manifest_version: 2, mode: 'CONSERVATIVE_SINGLETON', decision_summary: {decision_count: 0}, history_status: 'CURRENT', run_id: baseRun.run_id}], next_cursor: null});
    renderPage(<Layer2EntitiesPage />, '/layer2/entities');
    expect(await screen.findByText('Kết quả xử lý M05')).toBeInTheDocument();
    expect(await screen.findByText('Đây là output batch, không phải canonical entity')).toBeInTheDocument();
    expect(await screen.findByText('Chưa có pair decision')).toBeInTheDocument();
  });

  it('renders an API error without inventing results', async () => {
    vi.mocked(management.getLayer2Overview).mockRejectedValue(new Error('gateway unavailable'));
    renderPage(<Layer2OverviewPage />);
    expect(await screen.findByText('Không tải được dữ liệu Layer 2')).toBeInTheDocument();
  });

  it('has no serious or critical accessibility violations on the M05 output view', async () => {
    vi.mocked(management.getLayer2Entities).mockResolvedValue({items: [{projection_kind: 'M05_BATCH', artifact_id: 'batch-1', source_display_name: 'Kho bán hàng', asset_display_name: 'sales.customers', manifest_version: 2, mode: 'CONSERVATIVE_SINGLETON', decision_summary: {decision_count: 0}, history_status: 'CURRENT', run_id: baseRun.run_id}], next_cursor: null});
    const {container} = renderPage(<Layer2EntitiesPage />, '/layer2/entities');
    await screen.findByText('Chưa có pair decision');
    const result = await axe.run(container);
    expect(result.violations.filter(item => ['serious', 'critical'].includes(item.impact ?? ''))).toEqual([]);
  }, 20_000);
});
