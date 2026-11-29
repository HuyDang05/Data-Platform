import {describe, expect, it} from 'vitest';
import {responseSchema} from './queryModel';
import {fieldLabel, formatValue, groupResults, maskedByResult, profile, shortLabels, sourceCoverage, summary, warningText} from './resultView';

const fact = (id: string, subject: string, predicate: string, value: unknown, extra: Record<string, unknown> = {}) => ({
  result_id: id, result_type: 'FACT', scope_key: 's1', payload: {subject_id: subject, predicate, statement: `${predicate} = x`, value, claim_kind: 'STRUCTURED_FIELD', lineage_completeness: 'MISSING', ...extra}, evidence_ids: ['ev-a'], citation_ids: [],
});

describe('knowledge result view', () => {
  it('formats typed values from the composer', () => {
    expect(formatValue({kind: 'TEXT', value: 'Lan Vũ'})).toBe('Lan Vũ');
    expect(formatValue({kind: 'ENUM', value: 'ACTIVE', currency: null, unit: null, items: null, entries: null})).toBe('ACTIVE');
    expect(formatValue({kind: 'OBJECT', value: null, entries: {district: {kind: 'TEXT', value: 'Quận 3'}, province: {kind: 'TEXT', value: 'TP HCM'}}})).toBe('Quận/huyện: Quận 3 · Tỉnh/thành: TP HCM');
    expect(formatValue({kind: 'MONEY', value: 125000, currency: 'VND'})).toBe('125.000 VND');
    expect(formatValue(2)).toBe('2');
    expect(formatValue(null)).toBe('—');
    expect(formatValue(true)).toBe('Có');
  });

  it('labels fields and explains warnings', () => {
    expect(fieldLabel('/full_name')).toBe('Họ tên');
    expect(fieldLabel('customer.order_count')).toBe('Số đơn hàng');
    expect(fieldLabel('/address/district')).toBe('Quận/huyện');
    expect(fieldLabel('/loyalty_points')).toBe('Loyalty points');
    expect(warningText('L4_M07_LINEAGE_INCOMPLETE')).toMatch(/nguồn gốc/);
    expect(warningText('SOMETHING_NEW')).toMatch(/Cảnh báo/);
  });

  it('groups results by subject, names a record by its name field and maps masking and evidence labels', () => {
    const response = responseSchema.parse({
      status: 'PARTIAL', snapshot_bindings: [],
      results: [
        fact('r1', 'rec-1', '/full_name', {kind: 'TEXT', value: 'Lan Vũ'}),
        fact('r2', 'rec-1', '/phone', {kind: 'PHONE', value: '***3399'}),
        fact('r3', 'ent_1', 'customer.order_count', 2, {claim_kind: 'ACCEPTED_FACT', lineage_completeness: 'PARTIAL'}),
        {result_id: 'r4', result_type: 'PATH', scope_key: 's1', payload: {relation_type: 'PLACED', source: {stable_id: 'ent_1', entity_type: 'CUSTOMER'}, target: {stable_id: 'ent_2', entity_type: 'ORDER'}}, evidence_ids: ['ev-b'], citation_ids: []},
      ],
      evidence: [{evidence_id: 'ev-a', kind: 'CURATED', artifact_id: 'a', artifact_version: 1, artifact_checksum: 'c'}, {evidence_id: 'ev-b', kind: 'GRAPH', artifact_id: 'b', artifact_version: 1, artifact_checksum: 'd'}],
      masked_fields: ['/results/1/payload/value', '/results/1/payload/statement', '/not/a/result'],
    });
    const groups = groupResults(response);
    expect(groups.map(group => [group.kind, group.title, group.rows.length])).toEqual([['record', 'Lan Vũ', 2], ['entity', 'Thực thể đã hợp nhất', 1], ['path', 'Quan hệ trong đồ thị', 1]]);
    expect(groups[0]!.rows[1]!.masked).toEqual(['value', 'statement']);
    expect(groups[2]!.rows[0]!.value).toBe('CUSTOMER ent_1 → ORDER ent_2');
    expect([...maskedByResult(response.masked_fields).keys()]).toEqual([1]);
    const view = summary(response);
    expect([view.fields, view.facts, view.paths, view.lineageGaps]).toEqual([2, 1, 1, 3]);
    const labels = shortLabels(response);
    expect(labels.evidence.get('ev-b')).toBe('E2');
    expect(labels.usedBy.get('ev-a')).toEqual([1, 2, 3]);
  });

  it('builds a profile card, folds technical fields and reports which sources answered', () => {
    const response = responseSchema.parse({
      status: 'PARTIAL',
      snapshot_bindings: [
        {scope_key: 's1', manifest_id: 'm1', manifest_version: 1, manifest_checksum: 'c1', receipt_id: 'r1'},
        {scope_key: 's2', manifest_id: 'm2', manifest_version: 1, manifest_checksum: 'c2', receipt_id: 'r2'},
      ],
      results: [
        fact('r1', 'ent_1', 'customer.order_count', 2),
        fact('r2', 'rec-1', '/phone', {kind: 'PHONE', value: '***3398'}),
        fact('r3', 'rec-1', '/full_name', {kind: 'TEXT', value: 'Lan Vũ'}),
        fact('r4', 'rec-1', '/status', {kind: 'ENUM', value: 'ACTIVE'}),
        fact('r5', 'rec-1', '/schema_version', 'schema_v2'),
        fact('r6', 'rec-1', '/customer_code', 'QH-CUST-003399'),
      ],
      evidence: [], masked_fields: ['/results/1/payload/value'],
    });
    const groups = groupResults(response);
    expect(groups[1]!.rows.filter(row => row.technical).map(row => row.label)).toEqual(['Schema version']);
    const card = profile(groups, 'CUSTOMER')!;
    expect(card.heading).toBe('Tóm tắt khách hàng');
    expect(card.name).toBe('Lan Vũ');
    expect(card.items.map(item => [item.label, item.value, item.masked, item.derived])).toEqual([
      ['Mã khách hàng', 'QH-CUST-003399', false, false], ['Trạng thái', 'ACTIVE', false, false], ['Điện thoại', '***3398', true, false], ['Số đơn hàng', '2', false, true],
    ]);
    expect(sourceCoverage(response)).toEqual({searched: ['s1', 's2'], answered: ['s1']});
    expect(profile([], 'CUSTOMER')).toBeNull();
  });
});
