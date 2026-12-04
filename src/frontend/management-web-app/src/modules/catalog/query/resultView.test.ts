import {describe, expect, it} from 'vitest';
import {responseSchema} from './query.model';
import {fieldLabel, formatValue, groupResults, maskedByResult, nodeText, pathTitle, shortLabels, sourceCoverage, summary, warningText} from './resultView';

const fact = (id: string, subject: string, predicate: string, value: unknown, extra: Record<string, unknown> = {}) => ({
  result_id: id, result_type: 'FACT', scope_key: 's1', payload: {subject_id: subject, predicate, statement: `${predicate} = x`, value, claim_kind: 'STRUCTURED_FIELD', lineage_completeness: 'MISSING', ...extra}, evidence_ids: ['ev-a'], citation_ids: [],
});

describe('[TC-UI-001][FR-15] knowledge result view', () => {
  it('formats typed values from the composer', () => {
    expect(formatValue({kind: 'TEXT', value: 'Lan Vũ'})).toBe('Lan Vũ');
    expect(formatValue({kind: 'ENUM', value: 'ACTIVE', currency: null, unit: null, items: null, entries: null})).toBe('ACTIVE');
    expect(formatValue({kind: 'OBJECT', value: null, entries: {district: {kind: 'TEXT', value: 'Quận 3'}, province: {kind: 'TEXT', value: 'TP HCM'}}})).toBe('District: Quận 3 · Province: TP HCM');
    expect(formatValue({kind: 'MONEY', value: 125000, currency: 'VND'})).toBe('125,000 VND');
    expect(formatValue(2)).toBe('2');
    expect(formatValue(null)).toBe('—');
    expect(formatValue(true)).toBe('Yes');
  });

  it('labels fields and explains warnings', () => {
    expect(fieldLabel('/full_name')).toBe('Full name');
    expect(fieldLabel('customer.order_count')).toBe('Order count');
    expect(fieldLabel('/address/district')).toBe('District');
    expect(fieldLabel('/loyalty_points')).toBe('Loyalty points');
    expect(warningText('L4_M07_LINEAGE_INCOMPLETE')).toMatch(/trace back/);
    expect(warningText('SOMETHING_NEW')).toMatch(/Warning/);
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
    // Paths answer a relationship question: they come first, summarized by what the anchor links to.
    expect(groups.map(group => [group.kind, group.title, group.rows.length])).toEqual([['path', 'Linked to 1 order', 1], ['record', 'Lan Vũ', 2], ['entity', 'Resolved entity', 1]]);
    expect(groups[0]!.rows[0]).toMatchObject({label: 'Placed', value: 'Customer ent_1 → Order ent_2'});
    expect(groups[1]!.rows[1]!.masked).toEqual(['value', 'statement']);
    expect([...maskedByResult(response.masked_fields).keys()]).toEqual([1]);
    const view = summary(response);
    expect([view.fields, view.facts, view.paths, view.lineageGaps]).toEqual([2, 1, 1, 3]);
    const labels = shortLabels(response);
    expect(labels.evidence.get('ev-b')).toBe('E2');
    expect(labels.usedBy.get('ev-a')).toEqual([1, 2, 3]);
  });

  it('folds technical fields and reports which sources answered', () => {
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
    expect(sourceCoverage(response)).toEqual({searched: ['s1', 's2'], answered: ['s1']});
  });

  it('names path endpoints by their business code and counts what the anchor links to', () => {
    const customer = {stable_id: 'ent_c', entity_type: 'CUSTOMER', label: 'QH-CUST-003399'};
    const paths = [
      {relation_type: 'PLACED', source: customer, target: {stable_id: 'ent_o1', entity_type: 'ORDER', label: 'QH-ORD-0006657'}},
      {relation_type: 'PLACED', source: customer, target: {stable_id: 'ent_o2', entity_type: 'ORDER'}},
      {relation_type: 'RAISED_BY', source: {stable_id: 'ent_t1', entity_type: 'TICKET_COMPLAINT', label: 'QH-TKT-0000775'}, target: customer},
    ];
    expect(pathTitle(paths)).toBe('Linked to 2 orders · 1 ticket');
    expect(nodeText(paths[0]!.target)).toBe('Order QH-ORD-0006657');
    expect(nodeText(paths[1]!.target)).toBe('Order ent_o2');
    expect(pathTitle([])).toBe('Graph relations');
  });
});
