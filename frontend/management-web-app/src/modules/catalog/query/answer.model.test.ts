import {describe, expect, it} from 'vitest';
import {buildDossier, documentHits, extractCodes, highlight, lineageCounts, lineageTrails, presentationOf, queryTerms, relationsOf, snippet} from './answer.model';
import {responseSchema} from './query.model';

const typed = (kind: string, value: unknown) => ({kind, value, currency: null, unit: null, items: null, entries: null});
const field = (subject: string, predicate: string, value: unknown, evidence = ['ev-rec']) => ({
  result_id: `${subject}${predicate}`, result_type: 'FACT', scope_key: 'mongo',
  payload: {subject_id: subject, predicate, statement: `${predicate} = x`, value, claim_kind: 'STRUCTURED_FIELD', lineage_completeness: 'COMPLETE', gap_codes: []}, evidence_ids: evidence, citation_ids: [],
});
const address = {kind: 'OBJECT', value: null, entries: {district: typed('TEXT', 'Quận giả lập 3'), province: typed('TEXT', 'TP Hồ Chí Minh'), region_label: typed('TEXT', 'QH-ZONE-15')}};
const record = (subject: string, source: string, created: string) => [
  field(subject, '/full_name', typed('TEXT', 'Lan Vũ')), field(subject, '/customer_code', typed('TEXT', 'QH-CUST-003399')),
  field(subject, '/status', typed('ENUM', 'ACTIVE')), field(subject, '/membership_tier', typed('TEXT', 'GOLD')), field(subject, '/phone', typed('PHONE', '***3398')),
  field(subject, '/address', address), field(subject, '/source_channel', typed('TEXT', 'QH-Market-B')), field(subject, '/source_id', typed('TEXT', source)),
  field(subject, '/created_at', typed('TEXT', created)), field(subject, '/schema_version', typed('TEXT', 'schema_v2')),
];
const CUSTOMER = responseSchema.parse({
  status: 'ANSWERED',
  snapshot_bindings: [{scope_key: 'mongo', manifest_id: 'm', manifest_version: 1, manifest_checksum: 'c', receipt_id: 'r'}],
  results: [
    {result_id: 'f1', result_type: 'FACT', scope_key: 'mongo', payload: {subject_id: 'ent_1', predicate: 'customer.ticket_count', value: 0, claim_kind: 'ACCEPTED_FACT', lineage_completeness: 'COMPLETE'}, evidence_ids: ['ev-fact'], citation_ids: []},
    ...record('rec-a', 'QH-CPR-0003747', '2026-10-15T06:15:08Z'),
    ...record('rec-b', 'QH-CPR-0003748', '2026-10-15T08:27:07Z'),
    {result_id: 'e1', result_type: 'FACT', scope_key: 'mongo', payload: {item_kind: 'STRUCTURED_ITEM', record: {item_type: 'CANONICAL_ENTITY', entity_id: 'ent_1', entity_type: 'CUSTOMER', entity_version: 1}, lineage_completeness: 'MISSING'}, evidence_ids: ['ev-ent'], citation_ids: []},
  ],
  evidence: [
    {evidence_id: 'ev-rec', kind: 'CURATED', artifact_id: 'art-rec', artifact_version: 1, artifact_checksum: 'x'},
    {evidence_id: 'ev-fact', kind: 'CURATED', artifact_id: 'art-fact', artifact_version: 1, artifact_checksum: 'y'},
    {evidence_id: 'ev-ent', kind: 'CURATED', artifact_id: 'art-ent', artifact_version: 1, artifact_checksum: 'z'},
  ],
  masked_fields: ['/results/5/payload/value/value', '/results/15/payload/value/value'],
});

describe('[TC-UI-001][FR-15] answer model', () => {
  it('chooses the presentation from the mode and the result types', () => {
    expect(presentationOf('STRUCTURED', CUSTOMER)).toBe('dossier');
    expect(presentationOf('AUTO', CUSTOMER)).toBe('dossier');
    expect(presentationOf('GRAPH', CUSTOMER)).toBe('graph');
    expect(presentationOf('LINEAGE', CUSTOMER)).toBe('lineage');
    expect(presentationOf('HYBRID', responseSchema.parse({status: 'PARTIAL', results: [{result_id: 'c', result_type: 'CHUNK', payload: {}}]}))).toBe('documents');
    expect(presentationOf('STRUCTURED', responseSchema.parse({status: 'NO_MATCH'}))).toBe('empty');
  });

  it('merges source records of one customer into a dossier', () => {
    const d = buildDossier(CUSTOMER, 'CUSTOMER');
    expect([d.kind, d.title, d.code, d.status?.text, d.location]).toEqual(['CUSTOMER', 'Lan Vũ', 'QH-CUST-003399', 'Active', 'Quận giả lập 3, TP Hồ Chí Minh']);
    expect(d.badges).toEqual(['Gold tier', 'QH-Market-B']);
    expect(d.records.map(item => item.reference)).toEqual(['QH-CPR-0003747', 'QH-CPR-0003748']);
    expect(d.sentence).toBe('Customer Lan Vũ (QH-CUST-003399) is active, Gold tier, based in Quận giả lập 3, TP Hồ Chí Minh. Profile resolved from 2 channel records (QH-Market-B). No complaint tickets.');
    const contact = d.sections.find(section => section.key === 'contact')!;
    expect(contact.rows.map(row => [row.label, row.text, row.masked])).toEqual([['Phone', '***3398', true], ['Address', 'Quận giả lập 3, TP Hồ Chí Minh (QH-ZONE-15)', false]]);
    // created_at differs per record: it lives in the records table, not in the merged account.
    expect(d.sections.find(section => section.key === 'account')!.rows.map(row => row.key)).toEqual(['membership_tier', 'status', 'source_channel']);
    expect(d.stats.map(stat => [stat.label, stat.value])).toEqual([['Complaint tickets', '0'], ['Resolved channel profiles', '2']]);
    expect(d.derived[0]).toMatchObject({key: 'customer.ticket_count', text: '0', index: 0});
    // source_id differs per record (it is the records table's reference), so only schema_version is technical.
    expect(d.technical.map(row => row.key)).toEqual(['schema_version']);
    expect(d.entity).toEqual({id: 'ent_1', version: 1, index: 21});
  });

  it('builds an order dossier with buyer, lines and payment', () => {
    const order = responseSchema.parse({
      status: 'ANSWERED',
      results: [
        field('o', '/order_id', typed('TEXT', 'QH-ORD-0003748')), field('o', '/status', typed('ENUM', 'DELIVERED_CLOSED')), field('o', '/fulfillment_status', typed('ENUM', 'DELIVERED_CLOSED')),
        field('o', '/buyer', {kind: 'OBJECT', entries: {full_name: typed('TEXT', 'Khách 3399'), email: typed('TEXT', '***'), customer_code: typed('TEXT', 'QH-CUST-003399')}}),
        field('o', '/order_lines', {kind: 'LIST', items: [{kind: 'OBJECT', entries: {sku_id: typed('TEXT', 'QH-SKU-000736'), quantity: typed('INTEGER', '1'), unit_price: typed('INTEGER', '475000'), line_total: typed('INTEGER', '475000')}}]}),
        field('o', '/price_subtotal', typed('INTEGER', '475000')), field('o', '/price_shipping', typed('INTEGER', '30000')), field('o', '/price_discount', typed('INTEGER', '0')),
        field('o', '/total_amount', typed('INTEGER', '505000')), field('o', '/payment_method', typed('TEXT', 'COD')), field('o', '/has_return', typed('BOOLEAN', false)),
        field('o', '/customer_code', typed('TEXT', 'QH-CUST-003399')),
      ],
      masked_fields: ['/results/3/payload/value/entries/email/value'],
    });
    const d = buildDossier(order, 'ORDER');
    expect([d.title, d.status?.text]).toEqual(['QH-ORD-0003748', 'Delivered · closed']);
    expect(d.parties[0]).toMatchObject({title: 'Buyer', name: 'Khách 3399', code: {code: 'QH-CUST-003399', kind: 'CUSTOMER'}});
    expect(d.parties[0]!.lines).toEqual([{label: 'Email', text: '***', masked: true}]);
    expect(d.lines).toEqual([{id: '', sku: 'QH-SKU-000736', quantity: '1', unitPrice: '475,000 ₫', total: '475,000 ₫'}]);
    expect(d.payment!.rows.map(row => `${row.label}=${row.text}`)).toEqual(['Subtotal=475,000 ₫', 'Shipping fee=30,000 ₫', 'Total paid=505,000 ₫']);
    expect(d.sentence).toBe('Order QH-ORD-0003748 placed by customer QH-CUST-003399, worth 505,000 ₫, paid by cash on delivery (COD). Status: delivered · closed; 1 line item; no returns.');
    // The fulfilment status repeats the order status and the customer code is the buyer's: neither is shown twice.
    expect(d.sections.flatMap(section => section.rows.map(row => row.key))).toEqual(['status', 'has_return']);
    expect(d.related).toEqual([]);
  });

  it('groups graph neighbours by relation, walking incoming edges from the anchor', () => {
    const customer = {stable_id: 'ent_c', entity_type: 'CUSTOMER', label: 'QH-CUST-000046'};
    const path = (relation: string, source: object, target: object) => ({result_id: relation + JSON.stringify(target), result_type: 'PATH', payload: {relation_type: relation, source, target}});
    const response = responseSchema.parse({status: 'ANSWERED', results: [
      path('PLACED', customer, {stable_id: 'ent_o1', entity_type: 'ORDER', label: 'QH-ORD-0000046'}),
      path('PLACED', customer, {stable_id: 'ent_o2', entity_type: 'ORDER', label: 'QH-ORD-0000047'}),
      path('RAISED_BY', {stable_id: 'ent_t', entity_type: 'TICKET_COMPLAINT', label: 'QH-TKT-0000046'}, customer),
      path('MENTIONS', {stable_id: 'ent_d', entity_type: 'DOCUMENT_MENTION'}, customer),
    ]});
    const map = relationsOf(response);
    expect(map.anchor).toEqual({id: 'ent_c', type: 'CUSTOMER', code: 'QH-CUST-000046'});
    expect(map.groups.map(group => [group.title, group.items.map(item => `${item.code ?? item.type}:${item.kind}:${item.outgoing}`)])).toEqual([
      ['Orders placed', ['QH-ORD-0000046:ORDER:true', 'QH-ORD-0000047:ORDER:true']], ['Complaint tickets', ['QH-TKT-0000046:TICKET:false']], ['Mentioned in documents', ['DOCUMENT_MENTION:null:false']],
    ]);
    expect(map.sentence).toBe('Customer QH-CUST-000046 linked to 2 orders, 1 complaint ticket and 1 document chunk mentioning it in the knowledge graph.');
  });

  it('ranks document passages per mode and groups them by document', () => {
    const chunk = (id: string, doc: string, ranking: object, text: string) => ({result_id: id, result_type: 'CHUNK', scope_key: 'drive', payload: {chunk_id: id, document_id: doc, document_type: 'CASE_NOTE', ranking, statement: text, gap_codes: ['SOURCE_PAGE_LOCATOR_UNAVAILABLE']}, evidence_ids: [`ev-${doc}`]});
    const response = responseSchema.parse({status: 'PARTIAL', results: [
      chunk('c2', 'd1', {fused_rank: 2, fused_score: 0.03, lexical_rank: 1, lexical_score: 12.5, dense_rank: 17, dense_score: 0.59}, 'Khoản hoàn tiền của đơn QH-ORD-2026-000058…'),
      chunk('c1', 'd2', {fused_rank: 1, fused_score: 0.032, dense_rank: 3, dense_score: 0.62}, 'Hồ sơ QH-TKT-2026-000065 của QH-CUST-000065, sản phẩm QH-SKU-0066.'),
    ], evidence: [{evidence_id: 'ev-d1', kind: 'VECTOR', artifact_id: 'chunks-1', artifact_version: 1, artifact_checksum: 'x'}]});
    const groups = documentHits(response, 'HYBRID');
    expect(groups.map(group => [group.documentId, group.typeLabel, group.hits[0]!.rank])).toEqual([['d2', 'Case note', 1], ['d1', 'Case note', 2]]);
    const [first, second] = [groups[0]!.hits[0]!, groups[1]!.hits[0]!];
    expect(first.lexical).toBeUndefined();
    expect(first.codes.map(code => [code.code, code.kind])).toEqual([['QH-CUST-000065', 'CUSTOMER'], ['QH-TKT-2026-000065', 'TICKET'], ['QH-SKU-0066', null]]);
    expect([second.truncated, second.text.endsWith('…'), second.pageUnknown, groups[1]!.artifact]).toEqual([true, false, true, {id: 'chunks-1', version: 1}]);
    expect(first.relevance).toBe(1);
  });

  it('highlights query terms regardless of accents and case, and cuts a focused snippet', () => {
    const terms = queryTerms('Hoàn tiền cho đơn hàng bị lỗi');
    expect(terms).toEqual(['hoan', 'tien', 'don', 'hang', 'loi']);
    expect(highlight('Đơn hàng được HOÀN TIỀN.', terms).filter(part => part.hit).map(part => part.text)).toEqual(['Đơn', 'hàng', 'HOÀN', 'TIỀN']);
    const long = `${'mở đầu '.repeat(80)}khoản hoàn tiền của đơn ${'kết thúc '.repeat(80)}`;
    const cut = snippet(long, terms, 120);
    expect(cut.cut).toBe(true);
    expect(cut.text).toMatch(/^….*hoàn tiền của đơn.* …$/);
    expect(extractCodes('khách QH-CUST-000046, đơn QH-ORD-0003748 và QH-CUST-000046')).toHaveLength(2);
  });

  it('groups results by the stored artifact they were read from', () => {
    const trails = lineageTrails(CUSTOMER);
    expect(trails.map(trail => [trail.artifact.id, trail.store, trail.label, trail.results.length, trail.complete, trail.missing])).toEqual([
      ['art-fact', 'L3-M01', 'Inferred facts: Complaint / ticket count', 1, 1, 0],
      ['art-rec', 'L3-M01', '2 source records · 20 fields', 20, 20, 0],
      ['art-ent', 'L3-M01', 'Resolved entity Customer', 1, 0, 1],
    ]);
    expect(lineageCounts(CUSTOMER)).toEqual({complete: 21, partial: 0, missing: 1, toFile: 21, total: 22});
    expect(lineageCounts(CUSTOMER, 'PATH').total).toBe(0);
  });
});
