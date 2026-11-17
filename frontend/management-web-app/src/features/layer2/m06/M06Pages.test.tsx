import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import axe from 'axe-core';
import {MemoryRouter} from 'react-router-dom';
import {describe, expect, it, vi} from 'vitest';
import * as management from '../../../api/management';
import {ReviewPair} from '../m05/components';
import {M06ResultsPage} from './SemanticResultsPage';

vi.mock('../../../api/management', () => ({
  getSemanticReadiness: vi.fn(),
  getSemanticProgress: vi.fn(),
  getSemanticSummary: vi.fn(),
  getM06Artifacts: vi.fn(),
  startSemanticEnrichment: vi.fn(),
  decideEntityReview: vi.fn(),
}));

function wrap(node: React.ReactNode) {
  const client = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(<AntApp><QueryClientProvider client={client}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider></AntApp>);
}

const readiness: management.SemanticReadiness = {
  available: true, mode: 'RULE_ONLY', ready_sources: 1, bindings: [],
  items: [
    {run_id: 'run-mongo', source_id: 's1', source_display_name: 'NoSQL-MongoDB', run_state: 'SUCCEEDED', policy_id: 'thesis-m01-m05-v1', m05_total: 10, m05_succeeded: 10, m06_total: 10, m06_pending: 0, m06_succeeded: 0, start_mode: 'EXTEND_RUN', ready: true, blocking_reason: null},
    {run_id: 'run-pdf', source_id: 's2', source_display_name: 'File-Unstructured', run_state: 'RUNNING', policy_id: 'thesis-m01-m05-v1', m05_total: 120, m05_succeeded: 80, m06_total: 120, m06_pending: 0, m06_succeeded: 0, start_mode: null, ready: false, blocking_reason: 'ENTITY_RESOLUTION_INCOMPLETE'},
  ],
};

const summary: management.SemanticSummary = {
  artifacts: 3, by_kind: {SEMANTIC_METADATA: 2, DERIVED_ASSESSMENT: 1},
  by_disposition: {ACCEPTED: 2, REVIEW_REQUIRED: 1},
  by_kind_disposition: {'SEMANTIC_METADATA:ACCEPTED': 1, 'SEMANTIC_METADATA:REVIEW_REQUIRED': 1, 'DERIVED_ASSESSMENT:ACCEPTED': 1},
  by_semantic_key: {'document.type': 1, 'document.topic': 1, 'ticket.first_response_sla': 1},
  policy: {object_id: 'thesis-semantic-rule-pack', version: 1, checksum: 'a'.repeat(64), rule_pack: 'RULE_PACK_V1', topics: ['SIZE_EXCHANGE'], claims: ['CASE_CLOSABLE'], document_types: ['CASE_NOTE'], first_response_sla: {HIGH: 120}},
};

const artifact: management.M06ArtifactItem = {
  artifact_id: 'art-1', logical_id: 'log-1', version: 1, kind: 'DERIVED_ASSESSMENT', semantic_key: 'ticket.first_response_sla',
  disposition: 'ACCEPTED', reason_codes: ['TICKET_FIRST_RESPONSE_SLA'], score_bp: 10000, calibration_state: 'CALIBRATED',
  subject: {owner: 'L2-M05', object_kind: 'ENTITY_SNAPSHOT', object_id: 'ent_ticket', label: 'QH-TKT-0000001'},
  object: null, linked_entity: null,
  value: {conclusion: 'BREACHED', minutes: 2880, priority: 'LOW', threshold_minutes: 1440},
  details: {conclusion_code: 'BREACHED'}, evidence: [{owner: 'L2-M04', kind: 'NORMALIZED_OUTPUT', object_id: 'out-1', support_role: 'PRIMARY'}],
  evidence_count: 1, created_at: '2026-11-17T09:00:00Z',
};

describe('M06 results', () => {
  it('lists eligible runs, starts M06 and shows rule outcomes with evidence-bound subjects', async () => {
    vi.mocked(management.getSemanticReadiness).mockResolvedValue(readiness);
    vi.mocked(management.getSemanticProgress).mockResolvedValue({state: 'NOT_STARTED', percent: 0, steps: {steps: 0, succeeded: 0, running: 0, queued: 0, failed: 0}, artifacts_by_kind: {}, artifacts_by_disposition: {}, runs: []});
    vi.mocked(management.getSemanticSummary).mockResolvedValue(summary);
    vi.mocked(management.getM06Artifacts).mockResolvedValue({items: [artifact], total: 1, next_offset: null});
    vi.mocked(management.startSemanticEnrichment).mockResolvedValue({run_ids: ['run-new'], extended: [{from_run_id: 'run-mongo', run_id: 'run-new'}], dispatched_steps: 10, outcome: 'STARTED'});

    const {container} = wrap(<M06ResultsPage />);

    expect(await screen.findByText('Mở rộng run đã xong (tái dùng M02–M05)')).toBeInTheDocument();
    expect(screen.getByText('M05 chưa hoàn tất')).toBeInTheDocument();
    expect(await screen.findByText('QH-TKT-0000001')).toBeInTheDocument();
    expect(screen.getByText('BREACHED')).toBeInTheDocument();
    expect(screen.getByText(/2880 phút \/ ngưỡng 1440/)).toBeInTheDocument();
    expect(screen.getByText('thesis-semantic-rule-pack v1')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('checkbox', {name: 'Chọn NoSQL-MongoDB'}));
    fireEvent.click(screen.getByRole('button', {name: /Bắt đầu Semantic Enrichment \(1 nguồn\)/}));
    await waitFor(() => expect(management.startSemanticEnrichment).toHaveBeenCalledWith(['run-mongo']));
    const result = await axe.run(container);
    expect(result.violations.filter(item => ['serious', 'critical'].includes(item.impact ?? '')).map(item => `${item.id}: ${item.nodes.map(node => node.html).join(' | ')}`)).toEqual([]);
  }, 90_000);
});

describe('M05 review decisions', () => {
  const review: management.ExplorerReview = {
    review_requirement_id: 'req-1', candidate_kind: 'TYPED_RELATION', relation_type: 'PLACED', reason_codes: ['TYPED_RELATION_REVIEW_REQUIRED'],
    members: ['m1', 'm2'], entities: ['ent_c', 'ent_o'], matched: [{left_role: 'PHONE', right_role: 'PHONE', value: '+8490000002'}],
    requirement_count: 2, requirement_ids: ['req-1', 'req-2'], status: 'PENDING', decision: null,
    sides: [
      {member: {member_id: 'm1', entity_type: 'CUSTOMER', source_display_name: 'NoSQL-MongoDB', asset_display_name: 'channel_customers', values: {PHONE: '+8490000002'}, states: {}, references: {}}, entity: null},
      {member: {member_id: 'm2', entity_type: 'ORDER', source_display_name: 'NoSQL-MongoDB', asset_display_name: 'orders', values: {PHONE: '+8490000002'}, states: {}, references: {}}, entity: null},
    ],
  };

  it('approves a pending pair with a note through a confirmation dialog', async () => {
    vi.mocked(management.decideEntityReview).mockResolvedValue({action: 'APPROVE', requirements: 2, created: 2, relations_created: 1, review: null});

    wrap(<ReviewPair review={review} />);

    expect(screen.getByText('Cần người duyệt')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', {name: /Duyệt – nối đơn hàng này với khách hàng/}));
    fireEvent.change(await screen.findByLabelText('Ghi chú quyết định'), {target: {value: 'đã gọi xác minh'}});
    fireEvent.click(screen.getByRole('button', {name: 'Duyệt'}));

    await waitFor(() => expect(management.decideEntityReview).toHaveBeenCalledWith('req-1', 'APPROVE', 'đã gọi xác minh'));
  });

  it('shows who decided instead of the actions once a pair is closed', () => {
    wrap(<ReviewPair review={{...review, status: 'REJECTED', decision: {action: 'REJECT', actor_id: 'operator', note: 'khác người', decided_at: '2026-11-17T09:00:00Z', relation_id: null}}} />);

    expect(screen.getByText('Đã từ chối · không nối')).toBeInTheDocument();
    expect(screen.getByText(/Từ chối bởi operator/)).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Từ chối'})).not.toBeInTheDocument();
  });
});
