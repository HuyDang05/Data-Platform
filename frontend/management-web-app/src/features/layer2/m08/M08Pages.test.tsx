import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {describe, expect, it, vi} from 'vitest';
import * as management from '../../../api/management';
import {M08ResultsPage} from './QualityResultsPage';

vi.mock('../../../api/management', () => ({
  getQualityReadiness: vi.fn(),
  startQualityReview: vi.fn(),
  getM08Report: vi.fn(),
  getM08Manifest: vi.fn(),
  getQualityDocumentResults: vi.fn(),
  getQualityReviewItems: vi.fn(),
  getQualityReviewItem: vi.fn(),
  decideQualityReviewItem: vi.fn(),
}));

function wrap(node: React.ReactNode) {
  const client = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(<AntApp><QueryClientProvider client={client}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider></AntApp>);
}

const rule: management.QualityRule = {
  rule_id: 'QR-009', name: 'VECTOR_INTEGRITY', dimension: 'VALIDITY_SCHEMA', blocking: true, waiver_policy: 'NEVER',
  weight: 1, scope: 'DOCUMENT', description: 'Vector hợp lệ',
};
const evaluation: management.QualityEvaluation = {
  report_id: 'report-1', gate: 'REVIEW_REQUIRED', content_score_bp: 9539, manifest_id: 'manifest-1', manifest_version: 1,
  completeness: 'PARTIAL', reason_code: null, evaluated_at: '2026-11-19T09:00:00Z',
};
const readiness: management.QualityReadiness = {
  available: true, ready_runs: 1,
  bundle: {bundle_id: 'thesis-m08-rules-v1', checksum: 'c'.repeat(64), rules: [rule], thresholds: {fail_below_bp: 8000, pass_from_bp: 9500}},
  items: [
    {run_id: 'run-pdf-0000', root_run_id: 'root', source_display_name: 'File-Unstructured', run_state: 'SUCCEEDED', policy_id: 'thesis-m01-m07-v1',
      unit_kind: 'DOCUMENTS', documents: 120, record_collections: 0,
      inputs: {M05: {total: 120, succeeded: 120}, M06: {total: 120, succeeded: 120}, M07: {total: 120, succeeded: 120}},
      m07_total: 120, m07_succeeded: 120, m08_state: null, m08_reason: null, start_mode: 'EXTEND_RUN', ready: true,
      blocking_reason: null, evaluation},
    {run_id: 'run-mongo-00', root_run_id: 'root-m', source_display_name: 'NoSQL-MongoDB', run_state: 'SUCCEEDED', policy_id: 'thesis-m01-m06-v1',
      unit_kind: 'RECORDS', documents: 0, record_collections: 10,
      inputs: {M05: {total: 10, succeeded: 10}, M06: {total: 10, succeeded: 10}},
      m07_total: 0, m07_succeeded: 0, m08_state: null, m08_reason: null, start_mode: 'EXTEND_RUN', ready: true,
      blocking_reason: null, evaluation: null},
    {run_id: 'run-mongo-01', root_run_id: 'root-m2', source_display_name: 'NoSQL-MongoDB', run_state: 'RUNNING', policy_id: 'thesis-m01-m08-v1',
      unit_kind: 'RECORDS', documents: 0, record_collections: 10, inputs: {M05: {total: 10, succeeded: 10}},
      m07_total: 0, m07_succeeded: 0, m08_state: 'RUNNING', m08_reason: null, start_mode: 'OPEN_GATE', ready: false,
      blocking_reason: 'QUALITY_STARTED', evaluation: null,
      progress: {run_id: 'run-mongo-01', state: 'RUNNING', phase: 'READ_M06_BODIES', done: 12000, total: 21150, percent: 28,
        started_at: '2026-11-20T00:00:00Z', updated_at: '2026-11-20T00:02:05Z', elapsed_seconds: 125, gate: null, error: null}},
  ],
};
const report = {
  ...evaluation, run_id: 'run-pdf-0000', root_run_id: 'root', snapshot_id: 's', policy_id: 'thesis-m01-m08-v1',
  reasons: ['PREREQUISITE_PENDING'], mean_score_bp: 9867, run_score_bp: 10000,
  documents: [{asset_id: 'a1', display_name: 'QH-DOC-0001.pdf', score_bp: 9539, gate: 'REVIEW_REQUIRED', reasons: [], statuses: {'QR-013': 'WARN'},
    failed_rules: ['QR-013'], dimension_scores: {}, semantic: {accepted: 9, pending: 4}, chunks: 2, unit_kind: 'DOCUMENT',
    semantic_results: 13, by_processor: {RULE: {ACCEPTED: 9}, MODEL: {REVIEW_REQUIRED: 4}}, cross_source_pending: 1},
    {asset_id: 'c1', display_name: 'customers', score_bp: 10000, gate: 'PASS', reasons: [], statuses: {}, failed_rules: [],
      dimension_scores: {}, semantic: {accepted: 30}, chunks: 0, unit_kind: 'RECORDS', records: 3500, semantic_results: 30,
      by_processor: {RULE: {ACCEPTED: 30}}, cross_source_pending: 0}],
  document_gates: {REVIEW_REQUIRED: 1}, run_rules: [], receipt_rules: [], rule_summary: {'QR-009': {PASS: 120}},
  manifest_stats: {}, thresholds: {fail_below_bp: 8000, pass_from_bp: 9500}, bundle: {id: 'thesis-m08-rules-v1', checksum: 'c'.repeat(64), rules: [rule]},
  input: {output_set_checksum: 'd'.repeat(64), documents: 120, other_assets: 0, embedding_sets: []},
} as management.QualityReport;
const manifest: management.QualityManifest = {
  manifest_id: 'manifest-1', logical_id: 'm08', version: 1, lifecycle: 'PUBLISHED', completeness: 'PARTIAL', checksum: 'e'.repeat(64),
  scope_key: 'run-lineage:root', root_run_id: 'root', workflow_snapshot_id: 's', input_root: 'd'.repeat(64), policy_root: 'c'.repeat(64),
  lineage_root: 'f'.repeat(64), quality_report_id: 'report-1', head: {manifest_id: 'manifest-1', revision: 1, is_current: true},
  groups: [{kind: 'SEMANTIC_ARTIFACTS', count: 1028, entries: []}],
  omissions: {count: 333, by_reason: {'SEMANTIC_ARTIFACTS:REVIEW_PENDING': 332, 'SEMANTIC_ARTIFACTS:CROSS_SOURCE_PENDING': 1}, items: []},
};
const item: management.QualityReviewItem = {
  requirement_id: 'art-1', artifact_id: 'art-1', artifact_kind: 'SEMANTIC_METADATA', semantic_key: 'document.topic.cod_reconciliation',
  decision_score_bp: 8750, support_coverage_bp: 10000, reason_codes: ['MODEL_ONLY_REQUIRES_REVIEW'], evidence: [],
  asset_id: 'a1', display_name: 'QH-DOC-0001.pdf', state: 'OPEN', action: null, reason: null, actor_id: null, decided_at: null,
  effect_state: null, receipt_state: null, result_artifact_id: null, version: 1, processors: ['MODEL'],
  value: 'cod_reconciliation',
};
const detail: management.QualityReviewDetail = {
  ...item, details: {metadata_type: 'TOPIC'}, value_details: {model_quote: 'đối soát COD', match_count: 0},
  evidence: [{owner: 'L2-M04', kind: 'NORMALIZED_DOCUMENT_ELEMENT', object_id: 'e3', support_role: 'PRIMARY',
    text: 'Biên bản xử lý chênh lệch tiền thu hộ COD', reading_order: 3}],
};

describe('M08 results page', () => {
  it('shows the report, the published manifest and records a review decision with a reason', async () => {
    vi.mocked(management.getQualityReadiness).mockResolvedValue(readiness);
    vi.mocked(management.getM08Report).mockResolvedValue(report);
    vi.mocked(management.getM08Manifest).mockResolvedValue(manifest);
    vi.mocked(management.getQualityReviewItems).mockResolvedValue({total: 1, counts: {OPEN: 332}, effects: {}, items: [item]});
    vi.mocked(management.getQualityReviewItem).mockResolvedValue(detail);
    vi.mocked(management.decideQualityReviewItem).mockResolvedValue({...item, state: 'DECIDED', action: 'APPROVE', effect_state: 'APPLIED'});
    vi.mocked(management.startQualityReview).mockResolvedValue({run_ids: ['run-2'], extended: [], dispatched_steps: 1, outcome: 'STARTED'});

    wrap(<M08ResultsPage />);

    expect((await screen.findAllByText('95.39%')).length).toBeGreaterThan(0);
    expect(await screen.findByText('Kết quả ngữ nghĩa đã chấp nhận (M06)')).toBeInTheDocument();
    expect(screen.getByText(/chờ duyệt: 332/)).toBeInTheDocument();
    expect(screen.getByText(/chờ run nguồn khác phát hành: 1/)).toBeInTheDocument();
    expect(screen.getAllByText('Bản ghi (Mongo)')).toHaveLength(2);
    expect(screen.getByText(/Tập bản ghi · 3\.500 bản ghi/)).toBeInTheDocument();
    expect(screen.getByText('Mô hình')).toBeInTheDocument();
    expect(screen.getByText(/Đọc nội dung kết quả M06 · 12\.000\/21\.150/)).toBeInTheDocument();
    expect(screen.getByText('Đã chạy 2 phút 5 giây')).toBeInTheDocument();

    expect(await screen.findByText('Chủ đề: Đối soát tiền thu hộ (COD)')).toBeInTheDocument();
    expect(screen.getByText('Rút ra từ: QH-DOC-0001.pdf')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /Xem bằng chứng/}));
    expect(await screen.findByText('Biên bản xử lý chênh lệch tiền thu hộ COD')).toBeInTheDocument();
    expect(screen.getByText('Chỉ mô hình (Gemini) tìm ra, luật không xác nhận')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /Chấp nhận kết quả này/}));
    const dialog = (await screen.findAllByRole('dialog')).find(node => within(node).queryByLabelText('Lý do'))!;
    fireEvent.change(within(dialog).getByLabelText('Lý do'), {target: {value: 'Đúng với nội dung hồ sơ'}});
    fireEvent.click(within(dialog).getByRole('button', {name: /Ghi quyết định/}));
    await waitFor(() => expect(management.decideQualityReviewItem).toHaveBeenCalledWith('art-1', 'APPROVE', 'Đúng với nội dung hồ sơ'));

    fireEvent.click(screen.getAllByRole('checkbox')[2]!);
    fireEvent.click(screen.getByRole('button', {name: /Bắt đầu kiểm định M08/}));
    await waitFor(() => expect(management.startQualityReview).toHaveBeenCalledWith(['run-mongo-00']));
  }, 30_000);
});
