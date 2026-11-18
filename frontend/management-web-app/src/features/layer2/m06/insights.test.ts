import {describe, expect, it} from 'vitest';
import type {EntityProfile, M06ArtifactItem} from '../../../api/management';
import {documentInsight, entityInsight} from './insights';

function item(partial: Partial<M06ArtifactItem> & Pick<M06ArtifactItem, 'artifact_id' | 'kind' | 'semantic_key'>): M06ArtifactItem {
  return {
    logical_id: partial.artifact_id, version: 1, disposition: 'ACCEPTED', reason_codes: [], score_bp: 10000, calibration_state: 'CALIBRATED',
    subject: {object_id: null, label: null}, object: null, linked_entity: null, value: null, processors: ['RULE'], details: {},
    evidence: [], evidence_count: 0, created_at: null, ...partial,
  };
}

// The real QH-CUST-000026 case from the thesis run.
const linhMai: EntityProfile = {
  kind: 'ENTITY',
  entity: {entity_id: 'ent_c', entity_type: 'CUSTOMER', title: 'Quý cô Linh Mai', subtitle: 'QH-CUST-000026', sources: ['NoSQL-MongoDB']},
  facts: [
    item({artifact_id: 'o', kind: 'ENRICHMENT_VALUE', semantic_key: 'customer.order_count', value: 2}),
    item({artifact_id: 't', kind: 'ENRICHMENT_VALUE', semantic_key: 'customer.ticket_count', value: 1}),
  ],
  related: [
    {relation_type: 'RAISED_BY', direction: 'IN', entity: {entity_id: 'tk', entity_type: 'TICKET_COMPLAINT', title: 'QH-TKT-0000026', subtitle: null, sources: []}, relation_artifact: null,
      facts: [item({artifact_id: 'sla', kind: 'DERIVED_ASSESSMENT', semantic_key: 'ticket.first_response_sla', details: {conclusion_code: 'WITHIN_SLA'}})]},
  ],
  documents: [{
    asset_id: 'pdf-30', document_name: 'QH-DOC-0030_size_exchange.pdf', artifacts: 5, accepted: 3, review_required: 2,
    document_type: item({artifact_id: 'type', kind: 'SEMANTIC_METADATA', semantic_key: 'document.type', value: {value: 'CASE_NOTE'}}),
    topics: [item({artifact_id: 'topic', kind: 'SEMANTIC_METADATA', semantic_key: 'document.topic.size_exchange', value: {value: 'SIZE_EXCHANGE'}, processors: ['RULE', 'MODEL']})],
    claims: [
      item({artifact_id: 'src', kind: 'SEMANTIC_CLAIM', semantic_key: 'document.claim.sources_consistent', details: {predicate: 'SOURCES_CONSISTENT', polarity: 'NEGATIVE', modality: 'FACT'}}),
      item({artifact_id: 'prov', kind: 'SEMANTIC_CLAIM', semantic_key: 'document.claim.conclusion_provisional', disposition: 'REVIEW_REQUIRED', processors: ['MODEL'], details: {predicate: 'CONCLUSION_PROVISIONAL', polarity: 'POSITIVE', modality: 'FACT'}}),
    ],
    summary: item({artifact_id: 'sum', kind: 'SEMANTIC_METADATA', semantic_key: 'document.summary', disposition: 'REVIEW_REQUIRED', processors: ['MODEL'], value: {value: 'Khách muốn đổi cỡ.'}}),
  }],
};

describe('Kết luận tổng', () => {
  it('turns accepted M06 findings into a business conclusion for a customer', () => {
    const insight = entityInsight(linhMai);

    expect(insight.status).toBe('ATTENTION');
    expect(insight.headline).toBe('Khách hàng Quý cô Linh Mai: cần chú ý — 1 vụ việc đang mở (Đổi cỡ sản phẩm).');
    expect(insight.points).toEqual([
      'Đã đặt 2 đơn hàng, gửi 1 ticket khiếu nại, được nhắc trong 1 tài liệu nghiệp vụ.',
      'Phản hồi khiếu nại: ticket được trả lời đúng hạn.',
      'Vụ việc “Đổi cỡ sản phẩm” (QH-DOC-0030_size_exchange.pdf) đang mở: các nguồn dữ liệu chưa thống nhất, cần kiểm tra.',
    ]);
    // The model-only "provisional" claim and the summary wait for a person.
    expect(insight.pending).toBe(2);
  });

  it('reports a quiet customer as normal and a breached ticket as attention', () => {
    const quiet = entityInsight({...linhMai, documents: []});
    expect(quiet.status).toBe('NORMAL');
    const late = entityInsight({...linhMai, documents: [], related: [{...linhMai.related[0]!, facts: [item({artifact_id: 'late', kind: 'DERIVED_ASSESSMENT', semantic_key: 'ticket.first_response_sla', details: {conclusion_code: 'BREACHED'}})]}]});
    expect(late.status).toBe('ATTENTION');
    expect(late.headline).toContain('1 ticket trễ hạn');
  });

  it('summarises a document with its business type, topic and status', () => {
    const insight = documentInsight({kind: 'DOCUMENT', document: linhMai.documents[0]!, mentions: [
      {asset_id: 'pdf-30', identifier: 'QH-CUST-000026', aliases: [], line: 2, text: null, linked: [{entity_id: 'ent_c', entity_type: 'CUSTOMER', title: 'Quý cô Linh Mai', subtitle: null, sources: []}]},
    ]});

    expect(insight.points).toEqual([
      'Ghi chú hồ sơ xử lý về: Đổi cỡ sản phẩm.',
      'Liên quan tới khách hàng Quý cô Linh Mai.',
      'Tình trạng: các nguồn dữ liệu chưa thống nhất, cần kiểm tra.',
    ]);
  });
});
