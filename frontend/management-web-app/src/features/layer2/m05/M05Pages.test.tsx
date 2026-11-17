import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {render, screen} from '@testing-library/react';
import axe from 'axe-core';
import {MemoryRouter, Route, Routes} from 'react-router-dom';
import {describe, expect, it, vi} from 'vitest';
import * as management from '../../../api/management';
import {M05EntityDetailPage} from './EntityDetailPage';
import {M05ResultsPage} from './EntityResultsPage';

vi.mock('../../../api/management', () => ({
  getEntityExplorerSummary: vi.fn(),
  getEntityExplorerEntities: vi.fn(),
  getEntityExplorerEntity: vi.fn(),
  getEntityExplorerReviews: vi.fn(),
}));

const ready: management.ExplorerStatus = {state: 'READY', refreshing: false, stage: 'Hoàn tất', done: 7, total: 7, error: null, elapsed_seconds: 0, built_at: '2026-11-17T03:30:00Z'};

const customer: management.EntityCard = {
  entity_id: 'ent_customer', entity_type: 'CUSTOMER', title: 'An Đặng', subtitle: 'QH-CUST-000081', member_count: 2,
  sources: ['NoSQL-MongoDB'], assets: ['quang_huy_commerce_2026.channel_customers'], relation_counts: {PLACED: 2, MENTIONS: 1},
  relation_summary: [{type: 'MENTIONS', direction: 'IN', count: 1}, {type: 'PLACED', direction: 'OUT', count: 2}], in_review: false, version: 1,
};

const summary: management.ExplorerSummary = {
  status: ready,
  sources: [
    {source_display_name: 'NoSQL-MongoDB', data_kind: 'MONGODB_DOCUMENTS', assets: 10, records: 57360, members: 12400},
    {source_display_name: 'File-Unstructured', data_kind: 'FILE_BYTES', assets: 120, records: 120, members: 486},
  ],
  members_by_type: {CUSTOMER: 4000, ORDER: 7500, TICKET_COMPLAINT: 900, DOCUMENT_MENTION: 486},
  entities_by_type: {CUSTOMER: 3500, ORDER: 7500, TICKET_COMPLAINT: 900, DOCUMENT_MENTION: 426},
  size_distribution: {CUSTOMER: {'1': 3050, '2': 400, '3': 50}},
  relations_by_type: {PLACED: 7050, RAISED_BY: 900, CONCERNS_ORDER: 900, MENTIONS: 84},
  decisions_by_zone: {AUTO_LINK: 11106, NO_LINK: 3884, NEEDS_REVIEW: 441},
  reviews: 441,
  out_of_scope: {ORDER_FACT_JOINED_BY_EXACT_ORDER_KEY: 39900},
  out_of_scope_by_asset: {'quang_huy_commerce_2026.payments': {ORDER_FACT_JOINED_BY_EXACT_ORDER_KEY: 8250}},
  cross_source: {entities_mentioned_in_documents: 84, documents_linked_to_records: 96},
  showcase: [customer],
};

const detail: management.EntityDetail = {
  ...customer,
  golden: [
    {role: 'TRUSTED_IDENTIFIER', canonical_path: '/customer_code', value: 'QH-CUST-000081', selected_member: 'm1', contributors: 2, distinct_values: 1, rule: 'POLICY'},
    {role: 'PHONE', canonical_path: '/phone', value: '+84880000040', selected_member: 'm1', contributors: 2, distinct_values: 1, rule: 'POLICY'},
  ],
  members: [
    {member_id: 'm1', entity_type: 'CUSTOMER', source_display_name: 'NoSQL-MongoDB', asset_display_name: 'channel_customers', values: {}, states: {}, references: {},
      record: {completeness: 'COMPLETE', fields: {'/source_channel': {state: 'VALID', value: 'QH-Web'}, '/customer_code': {state: 'VALID', value: 'QH-CUST-000081'}, '/phone': {state: 'VALID', value: '+84880000040'}}}},
    {member_id: 'm2', entity_type: 'CUSTOMER', source_display_name: 'NoSQL-MongoDB', asset_display_name: 'channel_customers', values: {}, states: {}, references: {},
      record: {completeness: 'REVIEW_REQUIRED', fields: {'/source_channel': {state: 'VALID', value: 'QH-Market-A'}, '/customer_code': {state: 'VALID', value: 'QH-CUST-000081'}, '/phone': {state: 'INVALID', value: null}}}},
  ],
  linking: [{zone: 'AUTO_LINK', reason_codes: ['DETERMINISTIC_SAME_TRUSTED_IDENTIFIER'], score_bp: 6000, conflicts: [], blocks: ['EXACT_IDENTIFIER'], members: ['m1', 'm2'], matched: [{left_role: 'TRUSTED_IDENTIFIER', right_role: 'TRUSTED_IDENTIFIER', value: 'QH-CUST-000081'}]}],
  relations: [
    {type: 'MENTIONS', direction: 'IN', total: 1, items: [{...customer, entity_id: 'ent_mention', entity_type: 'DOCUMENT_MENTION', title: 'QH-CUST-000081', subtitle: null, member_count: 1, relation_counts: {}, mentions: [{mention_type: 'CUSTOMER_CODE', document_name: 'QH-DOC-0090_entity_ambiguity.pdf', reading_order: 2, text: 'khách QH-CUST-000081 liên hệ về đơn', value: 'QH-CUST-000081'}]}]},
    {type: 'PLACED', direction: 'OUT', total: 2, items: [{...customer, entity_id: 'ent_order', entity_type: 'ORDER', title: 'QH-ORD-0004081', subtitle: 'QH-CUST-000081', member_count: 1, relation_counts: {}, golden: [{role: 'AMOUNT', canonical_path: '/total_amount', value: '1215000', selected_member: 'o1', contributors: 1, distinct_values: 1, rule: null}]}]},
  ],
  near_misses: [{zone: 'NO_LINK', reason_codes: ['FATAL_CONFLICT'], score_bp: 615, conflicts: [{code: 'TRUSTED_IDENTIFIER_CONFLICT', severity: 'FATAL'}], blocks: ['NAME_PREFIX'], matched: [{left_role: 'NAME', right_role: 'NAME', value: 'An Đặng'}], other_card: {...customer, entity_id: 'ent_other', subtitle: 'QH-CUST-002233'}}],
  near_miss_total: 4,
  reviews: [],
};

function renderAt(path: string) {
  const client = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(<AntApp><QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><Routes>
    <Route path="/layer2/entities" element={<M05ResultsPage />} />
    <Route path="/layer2/entities/:entityId" element={<M05EntityDetailPage />} />
  </Routes></MemoryRouter></QueryClientProvider></AntApp>);
}

describe('M05 results', () => {
  it('explains the input-to-entity flow, the key outcomes and lists entities', async () => {
    vi.mocked(management.getEntityExplorerSummary).mockResolvedValue(summary);
    vi.mocked(management.getEntityExplorerEntities).mockResolvedValue({status: ready, items: [customer], total: 1, next_offset: null});

    const {container} = renderAt('/layer2/entities');

    expect(await screen.findByText('Từ dữ liệu rời rạc đến thực thể hợp nhất')).toBeInTheDocument();
    expect(screen.getByText('Nối PDF với dữ liệu MongoDB')).toBeInTheDocument();
    expect(screen.getByText(/được nhắc đích danh trong 96 tài liệu PDF/)).toBeInTheDocument();
    expect(screen.getByText(/400 người có 2 hồ sơ, 50 người có 3 hồ sơ/)).toBeInTheDocument();
    expect(screen.getByText('Chặn gộp nhầm')).toBeInTheDocument();
    expect(await screen.findByText('1 thực thể')).toBeInTheDocument();
    expect(screen.getAllByText('An Đặng').length).toBeGreaterThan(0);
    const result = await axe.run(container);
    expect(result.violations.filter(item => ['serious', 'critical'].includes(item.impact ?? ''))).toEqual([]);
  }, 90_000);

  it('shows build progress instead of empty results while the index is loading', async () => {
    vi.mocked(management.getEntityExplorerSummary).mockResolvedValue({status: {...ready, state: 'BUILDING', stage: 'Đọc thực thể', done: 2, built_at: null}});

    renderAt('/layer2/entities');

    expect(await screen.findByText('Đang tổng hợp kết quả Entity Resolution…')).toBeInTheDocument();
    expect(screen.getByText(/Bước hiện tại: Đọc thực thể/)).toBeInTheDocument();
  });

  it('shows the golden record, its source records, why they merged, links and blocked look-alikes', async () => {
    vi.mocked(management.getEntityExplorerEntity).mockResolvedValue(detail);

    renderAt('/layer2/entities/ent_customer');

    expect(await screen.findByText('Bản ghi hợp nhất (golden record)')).toBeInTheDocument();
    expect(screen.getByText('Được hợp nhất từ 2 hồ sơ nguồn')).toBeInTheDocument();
    expect(screen.getByText('QH-Market-A')).toBeInTheDocument();
    expect(screen.getByText('Không hợp lệ')).toBeInTheDocument();
    expect(screen.getByText(/Tự động gộp: trùng mã định danh tin cậy/)).toBeInTheDocument();
    expect(screen.getAllByText('Được nhắc trong tài liệu PDF').length).toBeGreaterThan(0);
    expect(screen.getByText(/QH-DOC-0090_entity_ambiguity.pdf/)).toBeInTheDocument();
    expect(screen.getByText('Hồ sơ tương tự nhưng KHÔNG được gộp')).toBeInTheDocument();
    expect(screen.getByText('Mã định danh khác nhau')).toBeInTheDocument();
    expect(screen.getByRole('img', {name: 'Sơ đồ quan hệ của thực thể'})).toBeInTheDocument();
  });
});
