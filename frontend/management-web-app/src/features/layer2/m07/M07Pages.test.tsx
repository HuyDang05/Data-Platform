import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {fireEvent, render, screen, waitFor} from '@testing-library/react';
import axe from 'axe-core';
import {MemoryRouter} from 'react-router-dom';
import {describe, expect, it, vi} from 'vitest';
import * as management from '../../../api/management';
import {M07ResultsPage} from './ChunkingResultsPage';

vi.mock('../../../api/management', () => ({
  getChunkingReadiness: vi.fn(),
  getChunkingProgress: vi.fn(),
  getChunkingSummary: vi.fn(),
  getChunkedDocuments: vi.fn(),
  getChunkSet: vi.fn(),
  searchChunks: vi.fn(),
  startChunkingEmbedding: vi.fn(),
  buildChunkingIndex: vi.fn(),
}));

function wrap(node: React.ReactNode) {
  const client = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(<AntApp><QueryClientProvider client={client}><MemoryRouter>{node}</MemoryRouter></QueryClientProvider></AntApp>);
}

const lexical: management.EmbeddingSet = {
  embedding_set_id: 'set-1', execution_kind: 'LEXICAL', profile_id: 'lexical-bm25:v1', profile_fingerprint: 'f'.repeat(64),
  representation: 'SPARSE_BM25', dimension: 4321, chunk_set_ids: ['cs-1'], vector_count: 140, collection_root: 'a'.repeat(64),
  sealed_at: '2026-11-18T10:00:00Z', terms: 4321,
};

const readiness: management.ChunkingReadiness = {
  available: true, ready_sources: 1,
  policy: {
    policy_id: 'thesis-m07-semantic-text', version: 1, checksum: 'c'.repeat(64), input_mode: 'SEMANTIC_TEXT', asset_scope: 'DOCUMENTS_ONLY',
    chunk: {min_tokens: 200, target_tokens: 500, hard_max_tokens: 700, overlap_tokens: 48, max_header_tokens: 160},
    tokenizer: 'm07-unicode-word-v1', analyzer_root: 'd'.repeat(64), synonym_groups: 13, masking: ['EMAIL', 'PHONE'],
  },
  profiles: {lexical: {execution_kind: 'LEXICAL', tokenizer: 'm07-unicode-word-v1', ready: true}, dense: {ready: false, reason: 'DENSE_MODEL_NOT_DOWNLOADED'}},
  items: [
    {run_id: 'run-pdf', source_id: 's2', source_display_name: 'File-Unstructured', run_state: 'SUCCEEDED', policy_id: 'thesis-m01-m06-v1', documents: 120, m06_total: 120, m06_succeeded: 120, m07_total: 120, m07_succeeded: 0, start_mode: 'EXTEND_RUN', ready: true, blocking_reason: null},
    {run_id: 'run-mongo', source_id: 's1', source_display_name: 'NoSQL-MongoDB', run_state: 'SUCCEEDED', policy_id: 'thesis-m01-m06-v1', documents: 0, m06_total: 0, m06_succeeded: 0, m07_total: 0, m07_succeeded: 0, start_mode: null, ready: false, blocking_reason: 'NO_DOCUMENTS'},
  ],
};

const summary: management.ChunkingSummary = {
  documents: 120, chunks: 140, excluded: 12, tokens: 42000, under_min: 90, masked: 7, with_context: 118,
  chunks_per_document: {'1': 100, '2': 20}, stored: {chunks: 140}, embedding_sets: {LEXICAL: lexical},
  profiles: readiness.profiles!,
};

const chunk: management.ChunkItem = {
  chunk_id: 'chunk-1', chunk_set_id: 'cs-1', ordinal: 0, input_mode: 'SEMANTIC_TEXT', token_count: 180, context_token_count: 40,
  under_min_reason: 'DOCUMENT_TOO_SHORT', oversized: false, content_state: 'VALIDATED', section_path: [],
  labels: {document_type: 'CASE_NOTE', topics: ['SIZE_EXCHANGE'], policies: [], mentions: {'CUSTOMER_REFERENCE:LINKED': 1}},
  line_range: [1, 24], header: '[Ngữ cảnh đã kiểm chứng]\nLoại tài liệu: Ghi chú hồ sơ xử lý',
  text: '[Ngữ cảnh đã kiểm chứng]\nLoại tài liệu: Ghi chú hồ sơ xử lý\nKhách muốn đổi sang cỡ khác.',
  lines: [{element_id: 'el-2', line_number: 2, role: 'PRIMARY', text: 'Khách muốn đổi sang cỡ khác.', masked: 0}],
};

describe('M07 results', () => {
  it('starts M07 for document runs, shows the index and searches chunks', async () => {
    vi.mocked(management.getChunkingReadiness).mockResolvedValue(readiness);
    vi.mocked(management.getChunkingProgress).mockResolvedValue({state: 'NOT_STARTED', percent: 0, steps: {steps: 0, succeeded: 0, running: 0, queued: 0, failed: 0}, totals: {}, embedding_sets: {}, runs: []});
    vi.mocked(management.getChunkingSummary).mockResolvedValue(summary);
    vi.mocked(management.getChunkedDocuments).mockResolvedValue({items: [{
      asset_id: 'asset-30', display_name: 'QH-DOC-0030_size_exchange.pdf', chunk_set_id: 'cs-1', chunks: 1, excluded: 0, tokens: 180,
      under_min: 1, masked: 0, elements: 24, header_dependencies: 4, input_mode: 'SEMANTIC_TEXT', labels: chunk.labels!,
    }], total: 1, next_offset: null});
    vi.mocked(management.searchChunks).mockResolvedValue({
      query: 'đổi size', mode: 'LEXICAL', available_modes: ['LEXICAL'], reason: null, reason_message: null, unknown_terms: [],
      hits: [{rank: 1, chunk_id: 'chunk-1', chunk_set_id: 'cs-1', score: 7.25, lexical_score: 7.25, dense_score: null, matched_terms: ['syn:size_exchange'], display_name: 'QH-DOC-0030_size_exchange.pdf', asset_id: 'asset-30', line_range: [1, 24], labels: chunk.labels, text: chunk.text, token_count: 180}],
    });
    vi.mocked(management.getChunkSet).mockResolvedValue({
      chunk_set_id: 'cs-1', display_name: 'QH-DOC-0030_size_exchange.pdf', asset_id: 'asset-30', input_mode: 'SEMANTIC_TEXT', labels: chunk.labels,
      summary: {}, manifest: {collection_root: 'e'.repeat(64)}, chunks: [chunk], exclusions: [{line_number: 7, reason_code: 'PUNCTUATION_ONLY', element_id: 'el-7', character_count: 5}],
    });
    vi.mocked(management.startChunkingEmbedding).mockResolvedValue({run_ids: ['run-new'], extended: [{from_run_id: 'run-pdf', run_id: 'run-new'}], dispatched_steps: 120, outcome: 'STARTED'});

    const {container} = wrap(<M07ResultsPage />);

    expect(await screen.findByText('Mở rộng run đã xong (tái dùng M02–M06)')).toBeInTheDocument();
    expect(screen.getByText('Không có tài liệu (bước 1 chỉ làm PDF)')).toBeInTheDocument();
    expect(screen.getByText('Chưa tải model bge-m3')).toBeInTheDocument();
    expect(await screen.findByText(/140 vector/)).toBeInTheDocument();
    expect((await screen.findAllByText('Đổi cỡ sản phẩm')).length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole('checkbox', {name: 'Chọn File-Unstructured'}));
    fireEvent.click(screen.getByRole('button', {name: /Bắt đầu Chunking & Embedding \(1 nguồn\)/}));
    await waitFor(() => expect(management.startChunkingEmbedding).toHaveBeenCalledWith(['run-pdf']));

    fireEvent.change(screen.getByRole('searchbox', {name: 'Câu hỏi tìm kiếm'}), {target: {value: 'đổi size'}});
    fireEvent.click(screen.getByRole('button', {name: /Tìm/}));
    await waitFor(() => expect(management.searchChunks).toHaveBeenCalledWith('đổi size', 'LEXICAL'));
    expect(await screen.findByText('dòng 1–24')).toBeInTheDocument();
    expect(screen.getByText(/Khớp: size_exchange/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', {name: 'QH-DOC-0030_size_exchange.pdf'}));
    expect(await screen.findByLabelText('Nhãn ngữ cảnh')).toBeInTheDocument();
    expect(screen.getAllByText('Khách muốn đổi sang cỡ khác.').length).toBeGreaterThan(0);
    expect(screen.getByText('Nội dung')).toBeInTheDocument();
    expect(screen.getByText('Dòng 7: Chỉ có ký hiệu, không có chữ')).toBeInTheDocument();

    const result = await axe.run(container);
    expect(result.violations.filter(item => ['serious', 'critical'].includes(item.impact ?? '')).map(item => `${item.id}: ${item.nodes.map(node => node.html).join(' | ')}`)).toEqual([]);
  }, 90_000);
});
