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
      documents: 120, m07_total: 120, m07_succeeded: 120, m08_state: null, m08_reason: null, start_mode: 'EXTEND_RUN', ready: true,
      blocking_reason: null, evaluation},
  ],
};
const report = {
  ...evaluation, run_id: 'run-pdf-0000', root_run_id: 'root', snapshot_id: 's', policy_id: 'thesis-m01-m08-v1',
  reasons: ['PREREQUISITE_PENDING'], mean_score_bp: 9867, run_score_bp: 10000,
  documents: [{asset_id: 'a1', display_name: 'QH-DOC-0001.pdf', score_bp: 9539, gate: 'REVIEW_REQUIRED', reasons: [], statuses: {'QR-013': 'WARN'},
    failed_rules: ['QR-013'], dimension_scores: {}, semantic: {accepted: 9, pending: 4}, chunks: 2}],
  document_gates: {REVIEW_REQUIRED: 1}, run_rules: [], receipt_rules: [], rule_summary: {'QR-009': {PASS: 120}},
  manifest_stats: {}, thresholds: {fail_below_bp: 8000, pass_from_bp: 9500}, bundle: {id: 'thesis-m08-rules-v1', checksum: 'c'.repeat(64), rules: [rule]},
  input: {output_set_checksum: 'd'.repeat(64), documents: 120, other_assets: 0, embedding_sets: []},
} as management.QualityReport;
const manifest: management.QualityManifest = {
  manifest_id: 'manifest-1', logical_id: 'm08', version: 1, lifecycle: 'PUBLISHED', completeness: 'PARTIAL', checksum: 'e'.repeat(64),
  scope_key: 'run-lineage:root', root_run_id: 'root', workflow_snapshot_id: 's', input_root: 'd'.repeat(64), policy_root: 'c'.repeat(64),
  lineage_root: 'f'.repeat(64), quality_report_id: 'report-1', head: {manifest_id: 'manifest-1', revision: 1, is_current: true},
  groups: [{kind: 'SEMANTIC_ARTIFACTS', count: 1028, entries: []}],
  omissions: {count: 332, by_reason: {'SEMANTIC_ARTIFACTS:REVIEW_PENDING': 332}, items: []},
};
const item: management.QualityReviewItem = {
  requirement_id: 'art-1', artifact_id: 'art-1', artifact_kind: 'SEMANTIC_METADATA', semantic_key: 'document.topic.cod',
  decision_score_bp: 8750, support_coverage_bp: 10000, reason_codes: ['MODEL_ONLY_REQUIRES_REVIEW'], evidence: [],
  asset_id: 'a1', display_name: 'QH-DOC-0001.pdf', state: 'OPEN', action: null, reason: null, actor_id: null, decided_at: null,
  effect_state: null, receipt_state: null, result_artifact_id: null, version: 1,
};

describe('M08 results page', () => {
  it('shows the report, the published manifest and records a review decision with a reason', async () => {
    vi.mocked(management.getQualityReadiness).mockResolvedValue(readiness);
    vi.mocked(management.getM08Report).mockResolvedValue(report);
    vi.mocked(management.getM08Manifest).mockResolvedValue(manifest);
    vi.mocked(management.getQualityReviewItems).mockResolvedValue({total: 1, counts: {OPEN: 332}, effects: {}, items: [item]});
    vi.mocked(management.decideQualityReviewItem).mockResolvedValue({...item, state: 'DECIDED', action: 'APPROVE', effect_state: 'APPLIED'});
    vi.mocked(management.startQualityReview).mockResolvedValue({run_ids: ['run-2'], extended: [], dispatched_steps: 1, outcome: 'STARTED'});

    wrap(<M08ResultsPage />);

    expect((await screen.findAllByText('95.39%')).length).toBeGreaterThan(0);
    expect(await screen.findByText('Kết quả ngữ nghĩa đã chấp nhận (M06)')).toBeInTheDocument();
    expect(screen.getByText(/chờ duyệt: 332/)).toBeInTheDocument();

    fireEvent.click(await screen.findByRole('button', {name: /Chấp nhận/}));
    const dialog = await screen.findByRole('dialog');
    fireEvent.change(within(dialog).getByLabelText('Lý do'), {target: {value: 'Đúng với nội dung hồ sơ'}});
    fireEvent.click(within(dialog).getByRole('button', {name: /Ghi quyết định/}));
    await waitFor(() => expect(management.decideQualityReviewItem).toHaveBeenCalledWith('art-1', 'APPROVE', 'Đúng với nội dung hồ sơ'));

    fireEvent.click(screen.getAllByRole('checkbox')[1]!);
    fireEvent.click(screen.getByRole('button', {name: /Bắt đầu kiểm định M08/}));
    await waitFor(() => expect(management.startQualityReview).toHaveBeenCalledWith(['run-pdf-0000']));
  }, 30_000);
});
