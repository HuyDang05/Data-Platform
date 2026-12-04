import {cleanup, fireEvent, render, screen, waitFor, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {resetSession} from '../../../shared/api';
import {ChunksPage} from './ChunksPage';
import {highlight, histogram, rangeOf, setOf, usableModes, type ChunksSummary} from './chunks.model';

const LEX = {embedding_set_id: 'e1', representation: 'SPARSE_BM25', dimension: 0, vector_count: 391, terms: 8214, sealed_at: '2026-11-24T03:58:12Z'};
const DENSE = {embedding_set_id: 'e2', representation: 'DENSE_FLOAT32_L2', dimension: 1024, vector_count: 391, profile_fingerprint: 'sha256:7c04', sealed_at: '2026-11-24T04:02:40Z'};
const SUMMARY = {
  documents: 120, chunks: 391, excluded: 37, tokens: 152340, under_min: 9, masked: 24, with_context: 391, chunks_per_document: {'1': 22, '2': 30, '7': 10},
  embedding_sets: {lex: LEX, dense: DENSE}, profiles: {lexical: {ready: true}, dense: {ready: true}},
};
const DOCS = {items: [
  {asset_id: 'a1', display_name: 'CS-0412.pdf', chunk_set_id: 'cs1', chunks: 2, excluded: 1, tokens: 640, under_min: 0, masked: 0, input_mode: 'SEMANTIC_TEXT', labels: {document_type: 'BIEN_BAN', topics: ['đổi trả'], claims: [], policies: []}},
  {asset_id: 'a2', display_name: 'CS-0413.pdf', chunk_set_id: 'cs2', chunks: 1, excluded: 0, tokens: 300, under_min: 0, masked: 0, input_mode: 'SEMANTIC_TEXT', labels: {topics: []}},
], total: 2, next_offset: null};
const SET = {
  chunk_set_id: 'cs1', display_name: 'CS-0412.pdf', input_mode: 'SEMANTIC_TEXT', labels: {document_type: 'BIEN_BAN', topics: ['đổi trả'], claims: [], policies: []},
  chunks: [
    {chunk_id: 'k1', ordinal: 1, token_count: 280, oversized: false, section_path: ['Mục 1'], line_range: [1, 4], text: '', header: 'Tài liệu: CS-0412.pdf › Mục 1', stats: {citation_coverage_bp: 10000, source_coverage_bp: 9800, masked: 0},
      lines: [{line_number: 1, role: 'DEPENDENCY_CONTEXT', text: '1.1 Tiếp nhận'}, {line_number: 2, role: 'PRIMARY', text: 'Khách báo lỗi nguồn điện'}]},
    {chunk_id: 'k2', ordinal: 2, token_count: 548, oversized: true, under_min_reason: null, section_path: [], line_range: [5, 9], text: 'nội dung', header: '', lines: []},
  ],
  exclusions: [{line_number: 54, reason_code: 'PAGE_FOOTER', character_count: 38}],
};
const SEARCH = {query: 'đổi trả bluetooth', mode: 'LEXICAL', available_modes: ['LEXICAL'], reason: null, reason_message: null, unknown_terms: ['bluetooth'], hits: [
  {rank: 1, chunk_id: 'k1', chunk_set_id: 'cs1', score: 4.2, lexical_score: 4.2, dense_score: null, matched_terms: ['đổi', 'trả'], display_name: 'CS-0412.pdf', line_range: [15, 19], text: 'Điều kiện đổi trả sản phẩm'},
]};
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(over: Record<string, (url: string) => Response> = {}) {
  const urls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const full = String(input);
    const url = full.split('?')[0] ?? '';
    urls.push(full);
    const table: Record<string, (url: string) => Response> = {
      '/chunking-embedding/summary': () => json(SUMMARY),
      '/chunking-embedding/documents': () => json(DOCS),
      '/chunk-sets/cs1': () => json(SET),
      '/chunk-sets/cs2': () => json({...SET, chunk_set_id: 'cs2', display_name: 'CS-0413.pdf', chunks: [], exclusions: []}),
      '/chunking-embedding/search': () => json(SEARCH),
      ...over,
    };
    const key = Object.keys(table).sort((a, b) => b.length - a.length).find(path => url.endsWith(path));
    return key ? table[key]!(full) : json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([{path: '/outputs/chunks', element: <ChunksPage />}, {path: '*', element: <p>khác</p>}], {initialEntries: ['/outputs/chunks']});
  render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
  return urls;
}

beforeEach(() => { localStorage.clear(); resetSession(); sessionStorage.clear(); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Chunks page', () => {
  it('shows KPIs, histogram, both embedding sets and the first chunk set with line roles', async () => {
    renderPage();
    expect(await screen.findByRole('heading', {name: 'Chunks & Search'})).toBeInTheDocument();
    expect(await screen.findByText('PII-masked chunks')).toBeInTheDocument();
    const lex = screen.getByRole('region', {name: 'Keyword index'});
    expect(within(lex).getByText('8,214')).toBeInTheDocument();
    expect(within(screen.getByRole('region', {name: 'Semantic index'})).getByText('1,024')).toBeInTheDocument();
    const detail = await screen.findByRole('region', {name: 'Document chunks'});
    expect(await within(detail).findByRole('heading', {name: 'CS-0412.pdf'})).toBeInTheDocument();
    expect(await within(detail).findByText('Khách báo lỗi nguồn điện')).toBeInTheDocument();
    expect(within(detail).getByText('too long')).toBeInTheDocument();
    expect(within(detail).getByText(/Skipped lines \(1/)).toBeInTheDocument();
    expect(within(detail).getByText('PAGE_FOOTER')).toBeInTheDocument();
  });

  it('switches chunk set when another document is picked and filters documents on the server', async () => {
    const urls = renderPage();
    const list = await screen.findByRole('complementary', {name: 'Documents'});
    fireEvent.click(await within(list).findByRole('button', {name: /CS-0413\.pdf/}));
    await waitFor(() => expect(urls.some(url => url.includes('/chunk-sets/cs2'))).toBe(true));
    fireEvent.change(within(list).getByLabelText('Search documents'), {target: {value: 'doi'}});
    await waitFor(() => expect(urls.some(url => url.includes('q=doi'))).toBe(true));
  });

  it('runs a search on Enter, highlights matched terms and lists unknown_terms', async () => {
    const urls = renderPage();
    const box = await screen.findByLabelText('Query');
    fireEvent.change(box, {target: {value: 'đổi trả bluetooth'}});
    fireEvent.keyDown(box, {key: 'Enter'});
    const section = screen.getByRole('region', {name: 'Try a search'});
    expect(await within(section).findByText('bluetooth')).toBeInTheDocument();
    expect(within(section).getByText('Term not in index')).toBeInTheDocument();
    expect(section.querySelectorAll('mark').length).toBe(2);
    expect(urls.some(url => url.includes('/search') && url.includes('mode=LEXICAL') && url.includes('limit=10'))).toBe(true);
  });

  it('locks DENSE and HYBRID when the dense profile is not ready', async () => {
    renderPage({'/chunking-embedding/summary': () => json({...SUMMARY, embedding_sets: {lex: LEX}, profiles: {lexical: {ready: true}, dense: {ready: false, reason: 'Thiếu model bge-m3'}}})});
    const radios = await screen.findByRole('radiogroup', {name: 'Search mode'});
    expect(within(radios).getByRole('radio', {name: /Semantic/})).toHaveAttribute('aria-disabled', 'true');
    fireEvent.click(within(radios).getByRole('radio', {name: /Hybrid/}));
    expect(await screen.findByText(/keyword search only/)).toBeInTheDocument();
    expect(screen.getAllByText('Model not ready.').length).toBeGreaterThan(0);
  });

  it('shows the not-configured state when M07 is off', async () => {
    renderPage({'/chunking-embedding/summary': () => json({code: 'L2_M07_RUNTIME_UNAVAILABLE'}, 503)});
    expect(await screen.findByText('Chunking & indexing is not enabled', {}, {timeout: 15000})).toBeInTheDocument();
  });
});

describe('chunks model', () => {
  it('builds the histogram, finds sets, highlights terms and decides modes', () => {
    expect(histogram({'1': 22, '2': 30, '7': 10, '9': 2}).map(b => [b.label, b.n])).toEqual([['1', 22], ['2', 30], ['3', 0], ['4', 0], ['5', 0], ['6+', 12]]);
    const summary = SUMMARY as unknown as ChunksSummary;
    expect(setOf(summary, 'SPARSE_BM25')?.vector_count).toBe(391);
    expect(highlight('Đổi trả, hàng', ['đổi', 'trả']).filter(part => part.hit).map(part => part.t)).toEqual(['Đổi', 'trả,']);
    expect(rangeOf([3, 5, 9])).toBe('3–9');
    expect(rangeOf(null)).toBe('—');
    expect(usableModes(summary, undefined)).toEqual({LEXICAL: true, DENSE: true, HYBRID: true});
    expect(usableModes(undefined, {available_modes: ['LEXICAL']} as never)).toEqual({LEXICAL: true, DENSE: false, HYBRID: false});
  });
});
