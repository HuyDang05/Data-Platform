import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession, setSession} from '../../../shared/api';
import {ReviewPage} from './ReviewPage';
import {highlightQuote, searchItems, searchPairs, valueShort, type ReviewItem, type ReviewPair} from './reviewModel';

const entity = (id: string, title: string, type = 'CUSTOMER') => ({entity_id: id, entity_type: type, title, subtitle: null, member_count: 1, sources: [], assets: [], in_review: true, version: 2});
const pair = (id: string, over: object = {}) => ({
  review_requirement_id: id, candidate_kind: 'TYPED_RELATION', relation_type: 'MENTIONS', reason_codes: ['NAME_SIMILAR'], matched: [{left_role: 'NAME', right_role: 'NAME', value: 'Nguyễn Văn A'}], requirement_count: 1, status: 'PENDING', decision: null,
  sides: [
    {member: {member_id: 'm1', entity_type: 'CUSTOMER', source_display_name: 'Mongo', asset_display_name: 'customers', values: {full_name: 'Nguyễn Văn A'}, states: {full_name: 'VALID'}}, entity: entity('e1', 'KH-004812 · Nguyễn Văn A')},
    {member: {member_id: 'm2', entity_type: 'DOCUMENT_MENTION', source_display_name: 'Drive', asset_display_name: 'CS-0431.pdf', values: {}, states: {}, mention: {document_name: 'CS-0431.pdf', reading_order: 7, text: 'Anh Nguyễn Văn A phản ánh giao chậm', value: 'Nguyễn Văn A'}}, entity: null},
  ], ...over,
});
const PAIRS = {status: {state: 'READY'}, total: 2, counts: {PENDING: 2}, items: [pair('p1'), pair('p2', {candidate_kind: 'SAME_ENTITY', relation_type: null, reason_codes: ['PHONE_PARTIAL']})]};
const item = (id: string, over: object = {}) => ({
  requirement_id: id, artifact_id: 'a-' + id, artifact_kind: 'SEMANTIC_METADATA', semantic_key: 'document.topic', decision_score_bp: 7480, support_coverage_bp: 5200, reason_codes: ['MODEL_ONLY_REQUIRES_REVIEW'], asset_id: 'as1', display_name: 'CS-0412.pdf',
  state: 'OPEN', action: null, reason: null, actor_id: null, decided_at: null, effect_state: null, receipt_state: null, result_artifact_id: null, processors: ['MODEL'], value: {value: 'Đối soát COD'}, value_details: {quote: 'tiền thu hộ COD'}, version: 1, ...over,
});
const ITEMS = {total: 3, counts: {OPEN: 2, DECIDED: 1}, effects: {}, items: [item('q1'), item('q2', {display_name: 'CS-0435.pdf'}), item('q3', {state: 'DECIDED', action: 'REJECT', reason: 'Không nêu', actor_id: 'operator', decided_at: '2026-11-24T03:10:00Z', effect_state: 'FAILED', receipt_state: 'FAILED'})]};
const DETAIL = {...item('q1'), details: {}, evidence: [{owner: 'L2-M04', kind: 'TEXT_SPAN', object_id: 'o1', support_role: 'PRIMARY', text: 'Sau khi giao hàng, tiền thu hộ COD sẽ được đối soát', reading_order: 14}]};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, (init?: RequestInit) => Response> = {}) {
  const calls: {url: string; method: string; body: string}[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const full = String(input);
    const url = full.split('?')[0] ?? '';
    calls.push({url: full, method: init?.method ?? 'GET', body: String(init?.body ?? '')});
    const table: Record<string, (init?: RequestInit) => Response> = {
      '/explorer/reviews': () => json(PAIRS),
      '/quality-review/review-items': () => json(ITEMS),
      '/quality-review/review-items/q1': () => json(DETAIL),
      '/reviews/p1/decision': () => json({action: 'REJECT', requirements: 1, created: 0, relations_created: 0}),
      '/review-items/q1/decision': () => json({requirement_id: 'q1'}),
      '/review-items/q3/reconcile': () => json({requirement_id: 'q3'}),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!(init) : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/quality/review', element: <ReviewPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/quality/review']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return calls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('Review workspace — M05 pairs', () => {
  it('lists pairs, shows both sides with the document excerpt and matched values', async () => {
    renderPage();
    const list = await screen.findByRole('complementary', {name: 'Danh sách'});
    expect(await within(list).findByText('Liên kết quan hệ · Nhắc đến')).toBeInTheDocument();
    const evidence = screen.getByRole('region', {name: 'Bằng chứng'});
    expect(await within(evidence).findByText(/Anh Nguyễn Văn A phản ánh giao chậm/)).toBeInTheDocument();
    expect(within(evidence).getByText('BÊN A')).toBeInTheDocument();
    expect(within(evidence).getByText('Chưa gắn thực thể')).toBeInTheDocument();
    expect(within(evidence).getByText('= Nguyễn Văn A')).toBeInTheDocument();
  });

  it('requires a note, then sends the decision and counts it', async () => {
    const calls = renderPage();
    const panel = await screen.findByRole('complementary', {name: 'Quyết định'});
    fireEvent.click(await within(panel).findByRole('button', {name: /REJECT/}));
    expect(await within(panel).findByText('Nhập ghi chú trước khi gửi.')).toBeInTheDocument();
    fireEvent.change(within(panel).getByLabelText('Ghi chú'), {target: {value: 'Hai người khác nhau'}});
    fireEvent.click(within(panel).getByRole('button', {name: /REJECT/}));
    await waitFor(() => expect(calls.some(call => call.method === 'POST' && call.url.endsWith('/reviews/p1/decision') && call.body.includes('"action":"REJECT"') && call.body.includes('Hai người khác nhau'))).toBe(true));
    expect(await screen.findByRole('status')).toHaveTextContent(/Đã bác bỏ/);
    expect(within(panel).getByText('1')).toBeInTheDocument();
    cleanup();
    renderPage();
    const again = await screen.findByRole('complementary', {name: 'Quyết định'});
    expect(within(again).getByText('1')).toBeInTheDocument();
  });

  it('only allows rejecting a merge pair and moves with the J key', async () => {
    renderPage();
    const list = await screen.findByRole('complementary', {name: 'Danh sách'});
    await within(list).findByText('Liên kết quan hệ · Nhắc đến');
    fireEvent.keyDown(list.parentElement!, {key: 'j'});
    const panel = screen.getByRole('complementary', {name: 'Quyết định'});
    expect(await within(panel).findByText(/chưa được hỗ trợ/)).toBeInTheDocument();
    expect(within(panel).getByRole('button', {name: /APPROVE/})).toBeDisabled();
  });

  it('shows a reload banner when the pair was re-evaluated (REVIEW-STALE)', async () => {
    renderPage({'/reviews/p1/decision': () => json({code: 'L2-M05-REVIEW-STALE', message: 'stale'}, 409)});
    const panel = await screen.findByRole('complementary', {name: 'Quyết định'});
    fireEvent.click(await within(panel).findByRole('button', {name: /Thêm ghi chú/}));
    fireEvent.change(within(panel).getByLabelText('Ghi chú'), {target: {value: 'ok'}});
    fireEvent.click(within(panel).getByRole('button', {name: /REJECT/}));
    expect(await screen.findByText('L2-M05-REVIEW-STALE')).toBeInTheDocument();
    expect(screen.getByRole('button', {name: 'Tải lại danh sách'})).toBeInTheDocument();
  });
});

describe('Review workspace — M08 items', () => {
  it('shows the value, quote, reasons in Vietnamese and the evidence lines with the quote highlighted', async () => {
    renderPage();
    fireEvent.click(await screen.findByRole('radio', {name: /Kết quả ngữ nghĩa/}));
    const evidence = screen.getByRole('region', {name: 'Bằng chứng'});
    expect(await within(evidence).findByText(/Chỉ do mô hình tạo/)).toBeInTheDocument();
    expect(await within(evidence).findByText(/Sau khi giao hàng/)).toBeInTheDocument();
    expect(evidence.querySelectorAll('mark').length).toBeGreaterThan(0);
    expect(screen.getByText(/Đã quyết định 1\/3/)).toBeInTheDocument();
  });

  it('submits a reason, and offers reconcile for a decided item whose effect FAILED', async () => {
    const calls = renderPage();
    fireEvent.click(await screen.findByRole('radio', {name: /Kết quả ngữ nghĩa/}));
    const panel = screen.getByRole('complementary', {name: 'Quyết định'});
    fireEvent.click(await within(panel).findByRole('button', {name: /Thêm lý do/}));
    fireEvent.change(within(panel).getByLabelText('Lý do'), {target: {value: 'Đúng nội dung'}});
    fireEvent.click(within(panel).getByRole('button', {name: /Chấp nhận kết quả này/}));
    await waitFor(() => expect(calls.some(call => call.url.endsWith('/review-items/q1/decision') && call.body.includes('"reason":"Đúng nội dung"') && call.body.includes('APPROVE'))).toBe(true));
    const list = screen.getByRole('complementary', {name: 'Danh sách'});
    fireEvent.click(within(list).getByRole('button', {name: /Đã bác bỏ/}));
    fireEvent.click(await screen.findByRole('button', {name: /Đối soát lại/}));
    await waitFor(() => expect(calls.some(call => call.url.endsWith('/review-items/q3/reconcile') && call.method === 'POST')).toBe(true));
  });
});

describe('Review workspace — access', () => {
  it('shows the forbidden state without a reviewing role', async () => {
    setSession({organizationId: 'thesis-org', principalId: 'viewer', roles: ['VIEWER']});
    renderPage();
    expect(await screen.findByText('Bạn không có quyền duyệt')).toBeInTheDocument();
  });
});

describe('review model', () => {
  it('searches queues, highlights the quote and shortens values', () => {
    expect(searchPairs(PAIRS.items as unknown as ReviewPair[], 'phone')).toHaveLength(1);
    expect(searchItems(ITEMS.items as unknown as ReviewItem[], 'CS-0435')).toHaveLength(1);
    expect(highlightQuote('Sau khi giao hàng, tiền thu hộ COD được đối soát', 'tiền thu hộ COD').map(part => [part.t, part.hit])).toEqual([['Sau khi giao hàng, ', false], ['tiền thu hộ COD', true], [' được đối soát', false]]);
    expect(highlightQuote('abc', 'xyz')).toEqual([{t: 'abc', hit: false}]);
    expect(valueShort({value: 'x'})).toBe('x');
    expect(valueShort({a: 1})).toBe('{"a":1}');
  });
});
