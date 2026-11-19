import {BlockOutlined, DatabaseOutlined, PlayCircleOutlined, ReloadOutlined, SearchOutlined} from '@ant-design/icons';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {
  Alert, App, Button, Card, Checkbox, Col, Descriptions, Drawer, Empty, Input, List, Pagination, Progress, Row,
  Segmented, Space, Spin, Statistic, Table, Tag, Typography,
} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useState} from 'react';
import {
  buildChunkingIndex, getChunkedDocuments, getChunkingProgress, getChunkingReadiness, getChunkingSummary, getChunkSet,
  searchChunks, startChunkingEmbedding,
  type ChunkedDocument, type ChunkingProgress, type ChunkingReadiness, type ChunkingReadinessItem, type ChunkingSummary,
  type ChunkItem, type ChunkLabels, type ChunkSearchMode, type EmbeddingSet,
} from '../../../api/management';
import {fmt} from '../m05/components';
import {documentTypeLabel, topicLabel} from '../m06/shared';

const startModeLabel: Record<string, string> = {
  OPEN_GATE: 'Mở cổng M07 của run hiện tại',
  EXTEND_RUN: 'Mở rộng run đã xong (tái dùng M02–M06)',
  RERUN_M07: 'Chạy lại M07 (cùng đầu vào cho ra đúng bộ đoạn cũ)',
};

const blockingLabel: Record<string, string> = {
  NO_DOCUMENTS: 'Không có tài liệu (bước 1 chỉ làm PDF)',
  SEMANTIC_ENRICHMENT_NOT_CONFIGURED: 'Run không có bước M06',
  SEMANTIC_ENRICHMENT_INCOMPLETE: 'M06 chưa hoàn tất',
  CHUNKING_STARTED: 'M07 đang chạy',
  CHUNKING_COMPLETED: 'M07 đã hoàn tất',
  RUN_NOT_ELIGIBLE: 'Run không đủ điều kiện',
};

const stateMeta: Record<ChunkingProgress['state'], {label: string; color: string}> = {
  NOT_STARTED: {label: 'Chưa bắt đầu', color: 'default'},
  WAITING_FOR_START: {label: 'Chờ mở cổng', color: 'gold'},
  RUNNING: {label: 'Đang chạy', color: 'processing'},
  RUNNING_WITH_FAILURES: {label: 'Đang chạy, có bước lỗi', color: 'warning'},
  SUCCEEDED: {label: 'Hoàn tất', color: 'success'},
  FAILED: {label: 'Thất bại', color: 'error'},
};

const modeLabel: Record<ChunkSearchMode, string> = {
  LEXICAL: 'A · Theo từ (BM25 + đồng nghĩa)',
  DENSE: 'B · Theo nghĩa (bge-m3)',
  HYBRID: 'C · Kết hợp (RRF)',
};

const lineRoleMeta: Record<string, {label: string; color: string}> = {
  PRIMARY: {label: 'Nội dung', color: 'blue'},
  OVERLAP: {label: 'Chồng đoạn', color: 'default'},
  DEPENDENCY_CONTEXT: {label: 'Ngữ cảnh phụ thuộc', color: 'purple'},
};

const exclusionLabel: Record<string, string> = {
  PUNCTUATION_ONLY: 'Chỉ có ký hiệu, không có chữ',
  EMPTY: 'Dòng trống',
};

function LabelTags({labels}: {labels: ChunkLabels | null | undefined}) {
  if (!labels) return null;
  const mentions = Object.values(labels.mentions ?? {}).reduce((sum, value) => sum + value, 0);
  return <Space size={[4, 4]} wrap>
    {labels.document_type && <Tag color="geekblue">{documentTypeLabel[labels.document_type] ?? labels.document_type}</Tag>}
    {(labels.topics ?? []).map(code => <Tag key={code} color="cyan">{topicLabel[code] ?? code}</Tag>)}
    {(labels.policies ?? []).map(code => <Tag key={code}>{code}</Tag>)}
    {mentions > 0 && <Tag>{fmt(mentions)} thực thể được nhắc</Tag>}
  </Space>;
}

function lines(range: [number, number] | null | undefined) {
  if (!range) return '—';
  return range[0] === range[1] ? `dòng ${range[0]}` : `dòng ${range[0]}–${range[1]}`;
}

const denseReason: Record<string, string> = {
  DENSE_PROFILE_DISABLED: 'Đã tắt trong cấu hình',
  DENSE_PROFILE_UNKNOWN: 'Profile không hợp lệ',
  DENSE_MODEL_ROOT_NOT_CONFIGURED: 'Chưa cấu hình thư mục model',
  DENSE_RUNTIME_NOT_INSTALLED: 'Chưa cài torch / sentence-transformers',
  DENSE_MODEL_NOT_DOWNLOADED: 'Chưa tải model bge-m3',
};

function PolicyDescription({readiness}: {readiness: ChunkingReadiness}) {
  const policy = readiness.policy;
  if (!policy) return null;
  const chunk = policy.chunk;
  const dense = readiness.profiles?.dense;
  return <Descriptions size="small" column={{xs: 1, md: 2}} style={{marginBottom: 12}} items={[
    {key: 'mode', label: 'Văn bản đầu vào', children: <Space><Tag color="blue">{policy.input_mode}</Tag><Typography.Text type="secondary">văn bản M04 + nhãn từ kết quả M06 đã chấp nhận</Typography.Text></Space>},
    {key: 'scope', label: 'Phạm vi', children: policy.asset_scope === 'DOCUMENTS_ONLY' ? 'Chỉ tài liệu (PDF); bản ghi bảng dùng truy vấn thường' : policy.asset_scope},
    {key: 'size', label: 'Cỡ đoạn (token)', children: chunk ? `tối thiểu ${chunk.min_tokens} · mục tiêu ${chunk.target_tokens} · tối đa ${chunk.hard_max_tokens} · chồng ${chunk.overlap_tokens} · nhãn ≤ ${chunk.max_header_tokens ?? '—'}` : '—'},
    {key: 'mask', label: 'Che dữ liệu nhạy cảm', children: policy.masking.length ? policy.masking.join(', ') : 'không'},
    {key: 'lexical', label: 'Profile A (LEXICAL)', children: <Space><Tag color="green">Sẵn sàng</Tag><Typography.Text type="secondary">{policy.synonym_groups} nhóm đồng nghĩa · bí danh mã đơn/ticket</Typography.Text></Space>},
    {key: 'dense', label: 'Profile B (theo nghĩa)', children: dense?.ready ? <Space wrap><Tag color="green">{dense.model_id ?? dense.profile_id}</Tag><Typography.Text type="secondary">{dense.revision ? `rev ${dense.revision.slice(0, 8)} · ` : ''}{dense.dimension} chiều · {dense.device ?? '—'}/{dense.dtype ?? '—'} · {dense.execution_kind}{dense.loaded === false ? ' · nạp khi dùng lần đầu' : ''}</Typography.Text></Space> : <Tag>{denseReason[dense?.reason ?? ''] ?? 'Chưa cấu hình'}</Tag>},
    {key: 'policy', label: 'Policy', children: <Typography.Text code>{policy.policy_id} v{policy.version} · {policy.checksum.slice(0, 12)}…</Typography.Text>},
  ]} />;
}

function StartCard() {
  const {message} = App.useApp();
  const cache = useQueryClient();
  const [selected, setSelected] = useState<string[]>([]);
  const query = useQuery({queryKey: ['layer2', 'm07', 'readiness'], queryFn: getChunkingReadiness, refetchInterval: 10_000});
  const launch = useMutation({
    mutationFn: () => startChunkingEmbedding(selected),
    onSuccess: result => {
      setSelected([]);
      void message.success(`Đã mở M07: ${result.dispatched_steps} bước được gửi đi${result.extended.length ? `, ${result.extended.length} run được mở rộng` : ''}`);
      void cache.invalidateQueries({queryKey: ['layer2']});
    },
  });
  const rows = query.data?.items ?? [];
  const chosen = rows.filter(row => selected.includes(row.run_id));
  const canStart = chosen.length > 0 && chosen.every(row => row.ready);
  const columns: ColumnsType<ChunkingReadinessItem> = [
    {title: 'Chọn', width: 72, render: (_, row) => <Checkbox aria-label={`Chọn ${row.source_display_name ?? row.run_id}`} disabled={!row.ready} checked={selected.includes(row.run_id)} onChange={event => setSelected(current => event.target.checked ? [...current, row.run_id] : current.filter(item => item !== row.run_id))} />},
    {title: 'Nguồn', render: (_, row) => <Space orientation="vertical" size={0}><Typography.Text strong>{row.source_display_name ?? row.source_id ?? '—'}</Typography.Text><Typography.Text type="secondary">{row.policy_id}</Typography.Text></Space>},
    {title: 'Tài liệu', render: (_, row) => fmt(row.documents)},
    {title: 'M06', render: (_, row) => row.m06_total ? <Progress size="small" aria-label={`Tiến độ M06 của ${row.source_display_name ?? row.run_id}`} percent={Math.round(row.m06_succeeded * 100 / row.m06_total)} format={() => `${row.m06_succeeded}/${row.m06_total}`} /> : '—'},
    {title: 'M07', render: (_, row) => row.m07_total ? `${fmt(row.m07_succeeded)}/${fmt(row.m07_total)}` : '—'},
    {title: 'Trạng thái', render: (_, row) => row.ready
      ? <Tag color="green">{startModeLabel[row.start_mode ?? ''] ?? 'Sẵn sàng'}</Tag>
      : <Tag color={row.blocking_reason === 'CHUNKING_COMPLETED' ? 'success' : 'default'}>{blockingLabel[row.blocking_reason ?? ''] ?? row.blocking_reason}</Tag>},
  ];
  return <Card title={<Space><PlayCircleOutlined />Khởi chạy Chunking &amp; Embedding</Space>}>
    <Typography.Paragraph>
      M07 cắt từng tài liệu thành các đoạn theo cấu trúc dòng, gắn đầu mỗi đoạn một nhãn ngữ cảnh lấy từ kết quả M06 <b>đã chấp nhận</b> (loại tài liệu, chủ đề, nhận định, chính sách, thực thể được nhắc), giữ trích dẫn tới từng dòng nguồn, rồi biểu diễn đoạn để tìm kiếm. M07 chỉ mở khi M06 của các tài liệu đã xong; run M01–M06 đã hoàn tất được mở rộng, tái dùng mọi kết quả M02–M06.
    </Typography.Paragraph>
    {query.data && <PolicyDescription readiness={query.data} />}
    {query.data && !query.data.available && <Alert type="warning" showIcon title="Runtime M07 chưa được cấu hình" description="Khởi động lại API và worker (scripts/dev_management.py) sau khi cập nhật mã để nạp M07." style={{marginBottom: 12}} />}
    {query.error && <Alert type="error" showIcon title="Không đọc được trạng thái M07" description={(query.error as Error).message} style={{marginBottom: 12}} />}
    <Table<ChunkingReadinessItem> rowKey="run_id" size="small" loading={query.isLoading} dataSource={rows} columns={columns} pagination={false} locale={{emptyText: 'Chưa có run nào'}} />
    <Space wrap style={{marginTop: 16}}>
      <Button type="primary" loading={launch.isPending} disabled={!canStart} onClick={() => launch.mutate()}>Bắt đầu Chunking &amp; Embedding ({selected.length} nguồn)</Button>
    </Space>
    {launch.error && <Alert type="error" showIcon title="Không thể bắt đầu M07" description={(launch.error as Error).message} style={{marginTop: 12}} />}
  </Card>;
}

function ProgressCard({progress}: {progress: ChunkingProgress}) {
  const meta = stateMeta[progress.state];
  const active = progress.runs.flatMap(run => run.steps.filter(step => step.state !== 'SUCCEEDED').map(step => ({...step, run: run.source_display_name})));
  return <Card title="Tiến độ M07" extra={<Tag color={meta.color}>{meta.label}</Tag>}>
    <Progress aria-label="Tiến độ M07 toàn cohort" percent={progress.percent} status={progress.state === 'FAILED' ? 'exception' : progress.state === 'SUCCEEDED' ? 'success' : 'active'} format={() => `${fmt(progress.steps.succeeded)}/${fmt(progress.steps.steps)} tài liệu`} />
    <Space wrap style={{marginTop: 8}}>
      <Tag color="blue">{fmt(progress.totals.chunks ?? 0)} đoạn</Tag>
      <Tag>{fmt(progress.totals.excluded ?? 0)} dòng bị bỏ qua</Tag>
      <Tag>{fmt(progress.totals.tokens ?? 0)} token</Tag>
      {progress.steps.failed > 0 && <Tag color="red">{fmt(progress.steps.failed)} bước lỗi</Tag>}
      {progress.embedding_sets.LEXICAL && <Tag color="green">Chỉ mục LEXICAL: {fmt(progress.embedding_sets.LEXICAL.vector_count)} vector</Tag>}
    </Space>
    {active.length > 0 && <Table size="small" style={{marginTop: 12}} rowKey="step_run_id" pagination={{pageSize: 8}} dataSource={active} columns={[
      {title: 'Nguồn', dataIndex: 'run'},
      {title: 'Tài liệu', dataIndex: 'asset_display_name'},
      {title: 'Trạng thái', dataIndex: 'state', render: (value: string) => <Tag>{value}</Tag>},
      {title: 'Lỗi', dataIndex: 'error_message', render: (value: string | null) => value ?? ''},
    ]} />}
  </Card>;
}

function EmbeddingSetRow({kind, set}: {kind: string; set: EmbeddingSet | undefined}) {
  if (!set) return <Typography.Text type="secondary">{kind === 'LEXICAL' ? 'Chưa dựng (tự dựng khi bước M07 cuối của run xong)' : 'Chưa cấu hình model theo nghĩa'}</Typography.Text>;
  return <Space orientation="vertical" size={0}>
    <Space wrap><Tag color="green">{set.execution_kind}</Tag><Typography.Text>{fmt(set.vector_count)} vector · {set.representation === 'SPARSE_BM25' ? `${fmt(set.terms ?? set.dimension)} từ vựng` : `${set.dimension} chiều`}</Typography.Text></Space>
    <Typography.Text type="secondary">profile <Typography.Text code>{set.profile_fingerprint.slice(0, 12)}…</Typography.Text> · {set.chunk_set_ids.length} bộ đoạn</Typography.Text>
  </Space>;
}

function SummaryCards({summary}: {summary: ChunkingSummary}) {
  const {message} = App.useApp();
  const cache = useQueryClient();
  const build = useMutation({
    mutationFn: buildChunkingIndex,
    onSuccess: result => {
      void message.success(`Đã dựng chỉ mục: ${fmt(result.chunks)} đoạn từ ${fmt(result.documents)} tài liệu`);
      void cache.invalidateQueries({queryKey: ['layer2', 'm07']});
    },
  });
  const average = summary.chunks ? Math.round(summary.tokens / summary.chunks) : 0;
  return <>
    <Row gutter={[16, 16]}>
      <Col xs={12} xl={6}><Card><Statistic title="Tài liệu đã chia đoạn" value={summary.documents} formatter={value => fmt(Number(value))} /></Card></Col>
      <Col xs={12} xl={6}><Card><Statistic title="Số đoạn" value={summary.chunks} formatter={value => fmt(Number(value))} /></Card></Col>
      <Col xs={12} xl={6}><Card><Statistic title="Token trung bình / đoạn" value={average} formatter={value => fmt(Number(value))} /></Card></Col>
      <Col xs={12} xl={6}><Card><Statistic title="Có nhãn ngữ cảnh M06" value={summary.with_context} suffix={`/ ${fmt(summary.documents)}`} formatter={value => fmt(Number(value))} /></Card></Col>
    </Row>
    <Card title={<Space><DatabaseOutlined />Bộ embedding hiện hành</Space>} extra={<Button icon={<ReloadOutlined />} loading={build.isPending} onClick={() => build.mutate()}>Dựng lại chỉ mục</Button>}>
      <Descriptions size="small" column={1} items={[
        {key: 'lexical', label: 'A · LEXICAL (BM25)', children: <EmbeddingSetRow kind="LEXICAL" set={summary.embedding_sets.LEXICAL} />},
        {key: 'dense', label: 'B · Theo nghĩa', children: <EmbeddingSetRow kind="DENSE" set={summary.embedding_sets.DENSE} />},
        {key: 'skip', label: 'Dòng bị bỏ qua', children: `${fmt(summary.excluded)} dòng không có chữ/số · ${fmt(summary.under_min)} đoạn ngắn hơn mức tối thiểu (tài liệu ngắn) · ${fmt(summary.masked)} giá trị bị che`},
        {key: 'distribution', label: 'Số đoạn / tài liệu', children: <Space wrap>{Object.entries(summary.chunks_per_document).map(([count, documents]) => <Tag key={count}>{count} đoạn: {fmt(documents)} tài liệu</Tag>)}</Space>},
      ]} />
      {build.error && <Alert type="error" showIcon title="Không dựng được chỉ mục" description={(build.error as Error).message} style={{marginTop: 12}} />}
    </Card>
  </>;
}

function SearchCard({onOpen}: {onOpen: (chunkSetId: string) => void}) {
  const [text, setText] = useState('');
  const [query, setQuery] = useState('');
  const [mode, setMode] = useState<ChunkSearchMode>('LEXICAL');
  const result = useQuery({queryKey: ['layer2', 'm07', 'search', query, mode], queryFn: () => searchChunks(query, mode), enabled: query.length > 0});
  const data = result.data;
  return <Card title={<Space><SearchOutlined />Thử tìm kiếm trên các đoạn</Space>}>
    <Space orientation="vertical" style={{width: '100%'}}>
      <Segmented<ChunkSearchMode> value={mode} onChange={setMode} options={(Object.keys(modeLabel) as ChunkSearchMode[]).map(value => ({value, label: modeLabel[value]}))} />
      <Input.Search aria-label="Câu hỏi tìm kiếm" placeholder="Ví dụ: khách muốn đổi size · QH-ORD-0000097 · doi soat tien thu ho" enterButton="Tìm" value={text} onChange={event => setText(event.target.value)} onSearch={value => setQuery(value.trim())} allowClear />
      {data?.reason_message && <Alert type="info" showIcon title={data.reason_message} />}
      {result.error && <Alert type="error" showIcon title="Không tìm được" description={(result.error as Error).message} />}
      {result.isFetching && <Spin />}
      {data && !result.isFetching && <List
        dataSource={data.hits}
        locale={{emptyText: <Empty description="Không có đoạn phù hợp" />}}
        renderItem={hit => <List.Item key={hit.chunk_id} actions={[<Button key="open" type="link" onClick={() => onOpen(hit.chunk_set_id)}>Xem tài liệu</Button>]}>
          <List.Item.Meta
            title={<Space wrap><Tag>#{hit.rank}</Tag><Typography.Text strong>{hit.display_name ?? hit.asset_id}</Typography.Text><Typography.Text type="secondary">{lines(hit.line_range)}</Typography.Text><Tag color="blue">điểm {hit.score.toFixed(3)}</Tag>{hit.lexical_score !== null && mode === 'HYBRID' && <Tag>BM25 {hit.lexical_score.toFixed(2)}</Tag>}{hit.dense_score !== null && <Tag>cosine {hit.dense_score.toFixed(3)}</Tag>}</Space>}
            description={<Space orientation="vertical" size={4} style={{width: '100%'}}>
              <LabelTags labels={hit.labels} />
              <Typography.Paragraph type="secondary" ellipsis={{rows: 3, expandable: true, symbol: 'xem thêm'}} style={{marginBottom: 0, whiteSpace: 'pre-line'}}>{hit.text}</Typography.Paragraph>
              {hit.matched_terms.length > 0 && <Typography.Text type="secondary">Khớp: {hit.matched_terms.slice(0, 8).map(term => term.replace(/^(w|b|id|syn):/, '')).join(', ')}</Typography.Text>}
            </Space>}
          />
        </List.Item>}
      />}
      {data && data.unknown_terms.length > 0 && <Typography.Text type="secondary">Không có trong từ vựng: {data.unknown_terms.slice(0, 8).map(term => term.replace(/^(w|b|id|syn):/, '')).join(', ')}</Typography.Text>}
    </Space>
  </Card>;
}

function ChunkCard({chunk}: {chunk: ChunkItem}) {
  const body = chunk.text.slice(chunk.header ? chunk.header.length + 1 : 0);
  return <Card size="small" title={<Space wrap><Tag color="blue">Đoạn {chunk.ordinal + 1}</Tag><Typography.Text type="secondary">{lines(chunk.line_range)} · {fmt(chunk.token_count)} token</Typography.Text>{chunk.under_min_reason && <Tag color="gold">Ngắn hơn mức tối thiểu</Tag>}{chunk.oversized && <Tag color="red">Vượt mức tối đa</Tag>}</Space>}>
    {chunk.header && <pre className="m07-chunk-header" aria-label="Nhãn ngữ cảnh">{chunk.header}</pre>}
    {chunk.lines?.length
      ? <Table
        size="small" pagination={false} rowKey={line => `${line.element_id}:${line.role}`} dataSource={chunk.lines}
        aria-label={`Dòng nguồn của đoạn ${chunk.ordinal + 1}`}
        columns={[
          {title: 'Dòng', dataIndex: 'line_number', width: 64},
          {title: 'Vai trò', dataIndex: 'role', width: 120, render: (value: string) => <Tag color={lineRoleMeta[value]?.color}>{lineRoleMeta[value]?.label ?? value}</Tag>},
          {title: 'Nội dung (trích dẫn tới dòng nguồn)', dataIndex: 'text'},
        ]}
      />
      : <Typography.Paragraph style={{whiteSpace: 'pre-line', marginBottom: 0}}>{body}</Typography.Paragraph>}
  </Card>;
}

function ChunkSetDrawer({chunkSetId, onClose}: {chunkSetId: string | null; onClose: () => void}) {
  const query = useQuery({queryKey: ['layer2', 'm07', 'chunk-set', chunkSetId], queryFn: () => getChunkSet(chunkSetId!), enabled: chunkSetId !== null});
  const data = query.data;
  return <Drawer open={chunkSetId !== null} onClose={onClose} size="large" title={data?.display_name ?? 'Bộ đoạn'}>
    {query.isLoading && <Spin />}
    {query.error && <Alert type="error" showIcon title="Không đọc được bộ đoạn" description={(query.error as Error).message} />}
    {data && <Space orientation="vertical" style={{width: '100%'}}>
      <LabelTags labels={data.labels} />
      <Descriptions size="small" column={1} items={[
        {key: 'mode', label: 'Văn bản đầu vào', children: data.input_mode},
        {key: 'chunks', label: 'Số đoạn', children: fmt(data.chunks.length)},
        {key: 'root', label: 'Collection root', children: <Typography.Text code>{String(data.manifest.collection_root ?? '').slice(0, 16)}…</Typography.Text>},
      ]} />
      {data.chunks.map(chunk => <ChunkCard key={chunk.chunk_id} chunk={chunk} />)}
      {data.exclusions.length > 0 && <Card size="small" title="Dòng bị bỏ qua">
        <List size="small" dataSource={data.exclusions} renderItem={item => <List.Item key={item.element_id}>Dòng {item.line_number}: {exclusionLabel[item.reason_code] ?? item.reason_code}</List.Item>} />
      </Card>}
    </Space>}
  </Drawer>;
}

function DocumentsCard({onOpen}: {onOpen: (chunkSetId: string) => void}) {
  const [q, setQ] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const query = useQuery({
    queryKey: ['layer2', 'm07', 'documents', q, page],
    queryFn: () => getChunkedDocuments({q: q || undefined, offset: (page - 1) * pageSize, limit: pageSize}),
  });
  const columns: ColumnsType<ChunkedDocument> = [
    {title: 'Tài liệu', render: (_, row) => <Button type="link" style={{padding: 0}} onClick={() => onOpen(row.chunk_set_id)}>{row.display_name}</Button>},
    {title: 'Nhãn ngữ cảnh (M06 đã chấp nhận)', render: (_, row) => <LabelTags labels={row.labels} />},
    {title: 'Dòng', align: 'right', render: (_, row) => fmt(row.elements)},
    {title: 'Đoạn', align: 'right', render: (_, row) => fmt(row.chunks)},
    {title: 'Bỏ qua', align: 'right', render: (_, row) => fmt(row.excluded)},
    {title: 'Token', align: 'right', render: (_, row) => fmt(row.tokens)},
  ];
  return <Card title={<Space><BlockOutlined />Tài liệu đã chia đoạn</Space>}>
    <Space orientation="vertical" style={{width: '100%'}}>
      <Input.Search aria-label="Lọc theo tên tài liệu" placeholder="Lọc theo tên file, ví dụ 0030" allowClear onSearch={value => { setQ(value.trim()); setPage(1); }} style={{maxWidth: 360}} />
      {query.error && <Alert type="error" showIcon title="Không đọc được danh sách tài liệu" description={(query.error as Error).message} />}
      <Table<ChunkedDocument> rowKey="chunk_set_id" size="small" loading={query.isLoading} dataSource={query.data?.items ?? []} columns={columns} pagination={false} locale={{emptyText: <Empty description="Chưa có tài liệu nào được chia đoạn" />}} />
      <Pagination current={page} pageSize={pageSize} total={query.data?.total ?? 0} showSizeChanger={false} showTotal={total => `${fmt(total)} tài liệu`} onChange={setPage} />
    </Space>
  </Card>;
}

export function M07ResultsPage() {
  const progress = useQuery({
    queryKey: ['layer2', 'm07', 'progress'], queryFn: getChunkingProgress,
    refetchInterval: data => (['RUNNING', 'RUNNING_WITH_FAILURES'].includes(data.state.data?.state ?? '') ? 5_000 : 30_000),
  });
  const summary = useQuery({queryKey: ['layer2', 'm07', 'summary'], queryFn: getChunkingSummary, refetchInterval: 30_000});
  const [open, setOpen] = useState<string | null>(null);
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div>
      <Typography.Text className="eyebrow">LAYER 2 · M07 · CHUNKING &amp; EMBEDDING</Typography.Text>
      <Typography.Title level={1}>Chia đoạn &amp; biểu diễn</Typography.Title>
      <Typography.Paragraph>M07 biến mỗi tài liệu thành các đoạn có kích thước kiểm soát, mỗi đoạn mang nhãn ngữ cảnh đã kiểm chứng và trích dẫn ngược về đúng dòng nguồn, rồi biểu diễn đoạn để truy hồi: A theo từ (BM25 + từ điển đồng nghĩa nghiệp vụ, khớp chính xác mã), B theo nghĩa (model embedding chạy local) và C kết hợp hai cách.</Typography.Paragraph>
    </div></div>
    <StartCard />
    {progress.data && progress.data.state !== 'NOT_STARTED' && <ProgressCard progress={progress.data} />}
    {summary.error && <Alert type="info" showIcon title="Chưa có kết quả M07" description={(summary.error as Error).message} />}
    {summary.data && <>
      <SummaryCards summary={summary.data} />
      <SearchCard onOpen={setOpen} />
      <DocumentsCard onOpen={setOpen} />
    </>}
    <ChunkSetDrawer chunkSetId={open} onClose={() => setOpen(null)} />
  </div>;
}
