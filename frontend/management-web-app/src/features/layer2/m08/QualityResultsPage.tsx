import {CheckCircleOutlined, CloseCircleOutlined, PlayCircleOutlined, ReloadOutlined, SafetyCertificateOutlined} from '@ant-design/icons';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {
  Alert, App, Button, Card, Col, Descriptions, Drawer, Empty, Input, Modal, Progress, Row, Segmented, Space, Spin, Statistic,
  Table, Tag, Tooltip, Typography,
} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useState} from 'react';
import {
  decideQualityReviewItem, getM08Manifest, getM08Report, getQualityDocumentResults, getQualityReadiness,
  getQualityReviewItem, getQualityReviewItems, startQualityReview,
  type QualityDocument, type QualityGate, type QualityReadinessItem, type QualityReviewItem, type QualityRuleOutcome,
} from '../../../api/management';
import {fmt} from '../m05/components';

const gateMeta: Record<QualityGate, {label: string; color: string}> = {
  PASS: {label: 'Đạt', color: 'success'},
  REVIEW_REQUIRED: {label: 'Đạt một phần (chờ duyệt)', color: 'gold'},
  FAIL: {label: 'Không đạt', color: 'error'},
};
const statusColor: Record<string, string> = {PASS: 'success', WARN: 'warning', FAIL: 'error', NOT_APPLICABLE: 'default', ERROR: 'magenta'};
const statusLabel: Record<string, string> = {PASS: 'Đạt', WARN: 'Cảnh báo', FAIL: 'Lỗi', NOT_APPLICABLE: 'Không áp dụng', ERROR: 'Lỗi kỹ thuật'};
const startModeLabel: Record<string, string> = {
  OPEN_GATE: 'Mở cổng M08 của run hiện tại',
  EXTEND_RUN: 'Mở rộng run đã xong (tái dùng M02–M07)',
  RERUN_M08: 'Chạy lại M08 (phản ánh kết quả duyệt mới)',
};
const blockingLabel: Record<string, string> = {
  WORK_NOT_CONFIGURED: 'Run không có bước M05–M07',
  UPSTREAM_INCOMPLETE: 'Còn bước M05–M07 chưa xong',
  QUALITY_STARTED: 'M08 đang chạy',
  RUN_NOT_ELIGIBLE: 'Run chưa đủ điều kiện',
};
const unitKindLabel: Record<string, {label: string; color: string}> = {
  DOCUMENTS: {label: 'Tài liệu (file)', color: 'blue'},
  RECORDS: {label: 'Bản ghi (Mongo)', color: 'purple'},
  MIXED: {label: 'Tài liệu + bản ghi', color: 'cyan'},
  DOCUMENT: {label: 'Tài liệu', color: 'blue'},
};
const groupLabel: Record<string, string> = {
  NORMALIZED_TEXT: 'Văn bản chuẩn hóa (M04)',
  NORMALIZED_RECORDS: 'Bản ghi chuẩn hóa (M04)',
  ENTITY_RESOLUTION: 'Hợp nhất thực thể (M05)',
  SEMANTIC_ARTIFACTS: 'Kết quả ngữ nghĩa đã chấp nhận (M06)',
  CHUNK_SETS: 'Bộ đoạn (M07)',
  EMBEDDING_SETS: 'Chỉ mục A/B (M07)',
};
const omissionLabel: Record<string, string> = {
  REVIEW_PENDING: 'chờ duyệt',
  UNIT_QUALITY_FAILED: 'đơn vị không đạt',
  DOCUMENT_QUALITY_FAILED: 'tài liệu không đạt',
  CROSS_SOURCE_PENDING: 'chờ run nguồn khác phát hành',
  DEPENDENCY_QUALITY_FAILED: 'phụ thuộc đơn vị không đạt',
};
const processorLabel: Record<string, string> = {RULE: 'Luật', MODEL: 'Mô hình', 'MODEL+RULE': 'Luật + mô hình'};
const processorKey = (items: string[] | null | undefined) => [...new Set(items?.length ? items : ['RULE'])].sort().join('+');

function ProcessorTag({items}: {items: string[] | null | undefined}) {
  const key = processorKey(items);
  return <Tag color={key === 'RULE' ? 'default' : key === 'MODEL' ? 'magenta' : 'geekblue'}>{processorLabel[key] ?? key}</Tag>;
}

const phaseLabel: Record<string, string> = {
  READ_RUN: 'Đọc run và các bước',
  READ_M07: 'Đọc đoạn & vector (M07)',
  READ_M06: 'Đọc lô kết quả M06',
  READ_M06_BODIES: 'Đọc nội dung kết quả M06',
  READ_M05: 'Đọc thực thể & quan hệ (M05)',
  READ_M04: 'Đọc văn bản / bản ghi (M04)',
  INTAKE: 'Mở mục cần duyệt',
  EVALUATE: 'Chấm 18 rule',
  PUBLISH: 'Ghi báo cáo & manifest',
  DONE: 'Hoàn tất',
  FAILED: 'Lỗi',
};
const duration = (seconds: number) => (seconds >= 60 ? `${Math.floor(seconds / 60)} phút ${seconds % 60} giây` : `${seconds} giây`);

function ProgressCell({item}: {item: QualityReadinessItem}) {
  const progress = item.progress;
  const running = !!item.m08_state && ['READY', 'DISPATCHED', 'RUNNING', 'RETRY_WAIT'].includes(item.m08_state);
  if (!progress || (!running && progress.state === 'SUCCEEDED')) {
    return item.m08_state ? <Tooltip title={item.m08_reason}><Tag>{item.m08_state}</Tag></Tooltip> : <>—</>;
  }
  if (!running && progress.state !== 'RUNNING') {
    return <Tooltip title={progress.error}><Tag color={progress.state === 'FAILED' ? 'error' : 'default'}>{item.m08_state ?? progress.state}</Tag></Tooltip>;
  }
  const counted = progress.total ? ` · ${fmt(progress.done ?? 0)}/${fmt(progress.total)}` : '';
  return <Space direction="vertical" size={0} style={{minWidth: 200}}>
    <Typography.Text style={{fontSize: 12}}>{phaseLabel[progress.phase] ?? progress.phase}{counted}</Typography.Text>
    <Progress percent={progress.percent} size="small" status={progress.state === 'FAILED' ? 'exception' : 'active'} />
    <Typography.Text type="secondary" style={{fontSize: 12}}>Đã chạy {duration(progress.elapsed_seconds)}</Typography.Text>
  </Space>;
}

function UnitKindTag({kind}: {kind: string | null | undefined}) {
  const meta = unitKindLabel[kind ?? ''];
  return meta ? <Tag color={meta.color}>{meta.label}</Tag> : <Tag>—</Tag>;
}

const bp = (value: number | null | undefined) => (value === null || value === undefined ? '—' : `${(value / 100).toFixed(2)}%`);

function GateTag({gate}: {gate: QualityGate | null | undefined}) {
  if (!gate) return <Tag>Chưa có</Tag>;
  return <Tag color={gateMeta[gate].color}>{gateMeta[gate].label}</Tag>;
}

function StatusTag({status}: {status: string}) {
  return <Tag color={statusColor[status] ?? 'default'}>{statusLabel[status] ?? status}</Tag>;
}

function RunsCard({onSelectReport}: {onSelectReport: (reportId: string) => void}) {
  const {message} = App.useApp();
  const client = useQueryClient();
  const [selected, setSelected] = useState<string[]>([]);
  const readiness = useQuery({
    queryKey: ['m08-readiness'], queryFn: getQualityReadiness,
    // Poll faster while a quality step runs so the progress bar moves.
    refetchInterval: query => (query.state.data?.items.some(item => item.progress?.state === 'RUNNING') ? 3_000 : 10_000),
  });
  const start = useMutation({
    mutationFn: (runIds: string[]) => startQualityReview(runIds),
    onSuccess: result => {
      message.success(`Đã mở M08: ${result.dispatched_steps} bước được gửi đi (${result.outcome}).`);
      setSelected([]);
      void client.invalidateQueries({queryKey: ['m08-readiness']});
    },
    onError: (error: Error) => message.error(error.message),
  });
  const data = readiness.data;
  const columns: ColumnsType<QualityReadinessItem> = [
    {title: 'Luồng (run)', key: 'run', render: (_, item) => <Space direction="vertical" size={0}>
      <Typography.Text strong copyable={{text: item.run_id}}>{item.run_id.slice(0, 8)}</Typography.Text>
      <Typography.Text type="secondary" style={{fontSize: 12}}>{item.policy_id}</Typography.Text>
    </Space>},
    {title: 'Nguồn dữ liệu', key: 'source', render: (_, item) => <Space direction="vertical" size={0}>
      <Typography.Text>{item.source_display_name ?? '—'}</Typography.Text>
      <UnitKindTag kind={item.unit_kind} />
    </Space>},
    {title: 'Đơn vị kiểm định', key: 'units', render: (_, item) => [
      item.documents ? `${fmt(item.documents)} tài liệu` : null,
      item.record_collections ? `${fmt(item.record_collections)} tập bản ghi` : null,
    ].filter(Boolean).join(' · ') || '—'},
    {title: 'Đầu vào M08 (bước đã xong)', key: 'inputs', render: (_, item) => Object.keys(item.inputs ?? {}).length
      ? <Space size={[4, 4]} wrap>{Object.entries(item.inputs).map(([module, value]) =>
        <Tag key={module} color={value.succeeded === value.total ? 'success' : 'warning'}>{module}: {fmt(value.succeeded)}/{fmt(value.total)}</Tag>)}</Space>
      : '—'},
    {title: 'Bước M08 / tiến độ', key: 'm08', render: (_, item) => <ProgressCell item={item} />},
    {title: 'Kết quả gần nhất', key: 'evaluation', render: (_, item) => item.evaluation
      ? <Space><GateTag gate={item.evaluation.gate} /><Button size="small" type="link" onClick={() => onSelectReport(item.evaluation!.report_id)}>Xem báo cáo</Button></Space>
      : '—'},
    {title: 'Cách bắt đầu', key: 'mode', render: (_, item) => item.ready
      ? <Tag color="blue">{startModeLabel[item.start_mode ?? ''] ?? item.start_mode}</Tag>
      : <Tag>{blockingLabel[item.blocking_reason ?? ''] ?? item.blocking_reason}</Tag>},
  ];
  return <Card title="Run có thể kiểm định" extra={<Space>
    <Button icon={<ReloadOutlined />} onClick={() => void readiness.refetch()}>Làm mới</Button>
    <Button type="primary" icon={<PlayCircleOutlined />} disabled={!selected.length || !data?.available} loading={start.isPending}
      onClick={() => start.mutate(selected)}>Bắt đầu kiểm định M08</Button>
  </Space>}>
    {readiness.isLoading ? <Spin /> : readiness.error ? <Alert type="error" message={(readiness.error as Error).message} /> : <>
      {!data?.available && <Alert type="warning" showIcon style={{marginBottom: 12}} message="M08 chưa sẵn sàng trong runtime hiện tại (cần khởi động lại bằng scripts/dev_management.py)." />}
      <Alert type="info" showIcon style={{marginBottom: 12}} message="M08 kiểm định theo luồng: mỗi tài liệu (M03→M07) hoặc mỗi tập bản ghi (M02→M06) là một đơn vị."
        description="Nên kiểm định luồng bản ghi (Mongo) trước luồng tài liệu: kết quả của tài liệu nhắc tới khách hàng/đơn hàng trong Mongo chỉ được phát hành khi các thực thể đó đã có trong manifest của luồng Mongo; nếu chưa, chúng được giữ lại (chờ run nguồn) và sẽ vào manifest ở lần chạy lại M08." />
      <Table rowKey="run_id" size="small" columns={columns} dataSource={data?.items ?? []} pagination={{pageSize: 8}}
        rowSelection={{selectedRowKeys: selected, onChange: keys => setSelected(keys as string[]),
          getCheckboxProps: item => ({disabled: !item.ready})}} />
      {data?.bundle && <Typography.Paragraph type="secondary" style={{marginTop: 8}}>
        Bộ rule <Typography.Text code>{data.bundle.bundle_id}</Typography.Text> ({data.bundle.rules.length} rule) · ngưỡng: dưới {bp(data.bundle.thresholds.fail_below_bp)} là không đạt, từ {bp(data.bundle.thresholds.pass_from_bp)} là đạt.
      </Typography.Paragraph>}
    </>}
  </Card>;
}

function DocumentDrawer({reportId, document, onClose}: {reportId: string; document: QualityDocument | null; onClose: () => void}) {
  const results = useQuery({
    queryKey: ['m08-doc', reportId, document?.asset_id], enabled: !!document,
    queryFn: () => getQualityDocumentResults(reportId, document!.asset_id),
  });
  const columns: ColumnsType<QualityRuleOutcome> = [
    {title: 'Rule', key: 'rule', width: 220, render: (_, item) => <Space direction="vertical" size={0}>
      <Typography.Text strong>{item.rule_id}</Typography.Text><Typography.Text type="secondary">{item.name}</Typography.Text>
    </Space>},
    {title: 'Kết quả', dataIndex: 'status', width: 120, render: (status: string) => <StatusTag status={status} />},
    {title: 'Đếm', key: 'count', width: 110, render: (_, item) => item.expected === null ? '—' : `${fmt(item.valid ?? 0)}/${fmt(item.expected)}`},
    {title: 'Chi tiết', key: 'detail', render: (_, item) => <Space direction="vertical" size={2}>
      <Typography.Text>{item.message}</Typography.Text>
      {item.proof && <Typography.Text type="secondary">Lý do không áp dụng: {item.proof}</Typography.Text>}
      {item.failure_count > 0 && <Typography.Text type="danger">{fmt(item.failure_count)} lỗi, ví dụ: {item.failures.slice(0, 3).join('; ')}</Typography.Text>}
      {Object.keys(item.measures).length > 0 && <Typography.Text type="secondary" style={{fontSize: 12}}>{JSON.stringify(item.measures)}</Typography.Text>}
    </Space>},
  ];
  return <Drawer width={960} open={!!document} onClose={onClose} title={document?.display_name ?? document?.asset_id}>
    {document && <Descriptions size="small" column={3} style={{marginBottom: 12}} items={[
      {key: 'g', label: 'Cổng', children: <GateTag gate={document.gate} />},
      {key: 's', label: 'Điểm QUALITY-1', children: bp(document.score_bp)},
      document.unit_kind === 'RECORDS'
        ? {key: 'c', label: 'Số bản ghi', children: fmt(document.records ?? 0)}
        : {key: 'c', label: 'Số đoạn', children: fmt(document.chunks)},
      {key: 'm', label: 'Kết quả M06', children: fmt(document.semantic_results ?? 0)},
      {key: 'x', label: 'Chờ run nguồn khác', children: fmt(document.cross_source_pending ?? 0)},
      {key: 'k', label: 'Loại', children: <UnitKindTag kind={document.unit_kind ?? 'DOCUMENT'} />},
    ]} />}
    {results.isLoading ? <Spin /> : <Table rowKey="rule_id" size="small" pagination={false} columns={columns} dataSource={results.data?.results ?? []} />}
  </Drawer>;
}

function ReportCard({reportId}: {reportId: string}) {
  const [document, setDocument] = useState<QualityDocument | null>(null);
  const [filter, setFilter] = useState<'ALL' | QualityGate>('ALL');
  const report = useQuery({queryKey: ['m08-report', reportId], queryFn: () => getM08Report(reportId)});
  const manifestId = report.data?.manifest_id ?? null;
  const manifest = useQuery({queryKey: ['m08-manifest', manifestId], enabled: !!manifestId, queryFn: () => getM08Manifest(manifestId!)});
  if (report.isLoading) return <Card><Spin /></Card>;
  if (report.error || !report.data) return <Alert type="error" message={(report.error as Error | null)?.message ?? 'Không tải được báo cáo'} />;
  const data = report.data;
  const rules = data.bundle.rules;
  const summaryRows = rules.map(rule => ({...rule, counts: data.rule_summary[rule.rule_id] ?? {}}));
  const documents = data.documents.filter(item => filter === 'ALL' || item.gate === filter);
  const docColumns: ColumnsType<QualityDocument> = [
    {title: 'Đơn vị', key: 'name', render: (_, item) => <Space direction="vertical" size={0}>
      <Typography.Text>{item.display_name ?? item.asset_id}</Typography.Text>
      <Typography.Text type="secondary" style={{fontSize: 12}}>
        {item.unit_kind === 'RECORDS' ? `Tập bản ghi · ${fmt(item.records ?? 0)} bản ghi` : `Tài liệu · ${fmt(item.chunks)} đoạn`} · {fmt(item.semantic_results ?? 0)} kết quả M06
      </Typography.Text>
    </Space>},
    {title: 'Nguồn kết quả M06', key: 'processors', width: 200, render: (_, item) => Object.keys(item.by_processor ?? {}).length
      ? <Space size={[4, 4]} wrap>{Object.entries(item.by_processor ?? {}).map(([key, counts]) =>
        <Tag key={key}>{processorLabel[key] ?? key}: {fmt(Object.values(counts).reduce((a, b) => a + b, 0))}</Tag>)}</Space>
      : '—'},
    {title: 'Điểm', dataIndex: 'score_bp', width: 100, sorter: (a, b) => a.score_bp - b.score_bp, render: bp},
    {title: 'Cổng', dataIndex: 'gate', width: 190, render: (gate: QualityGate) => <GateTag gate={gate} />},
    {title: 'Rule chưa đạt', dataIndex: 'failed_rules', render: (items: string[], item) => items.length
      ? <Space size={[4, 4]} wrap>{items.map(rule => <Tag key={rule} color={statusColor[item.statuses[rule] ?? '']}>{rule}</Tag>)}</Space> : '—'},
    {title: 'M06 chờ duyệt', key: 'pending', width: 110, render: (_, item) => fmt(item.semantic?.pending ?? 0)},
    {title: 'Chờ run nguồn', key: 'cross', width: 110, render: (_, item) => fmt(item.cross_source_pending ?? 0)},
    {title: '', key: 'open', width: 90, render: (_, item) => <Button size="small" onClick={() => setDocument(item)}>Chi tiết</Button>},
  ];
  return <Space direction="vertical" size={16} style={{width: '100%'}}>
    <Card title={<Space><SafetyCertificateOutlined />Báo cáo chất lượng <Typography.Text type="secondary" copyable={{text: data.report_id}}>{data.report_id.slice(0, 12)}</Typography.Text></Space>}>
      <Row gutter={16}>
        <Col xs={12} md={4}><Statistic title="Kết luận" valueRender={() => <GateTag gate={data.gate} />} /></Col>
        <Col xs={12} md={4}><Statistic title="Điểm nội dung (thấp nhất)" value={bp(data.content_score_bp)} /></Col>
        <Col xs={12} md={4}><Statistic title="Điểm trung bình" value={bp(data.mean_score_bp)} /></Col>
        <Col xs={12} md={4}><Statistic title="Đơn vị đạt" value={`${fmt(data.document_gates.PASS ?? 0)} / ${fmt(data.documents.length)}`} /></Col>
        <Col xs={12} md={4}><Statistic title="Đạt một phần" value={fmt(data.document_gates.REVIEW_REQUIRED ?? 0)} /></Col>
        <Col xs={12} md={4}><Statistic title="Không đạt" value={fmt(data.document_gates.FAIL ?? 0)} /></Col>
      </Row>
      {data.reasons.length > 0 && <Typography.Paragraph type="secondary" style={{marginTop: 12}}>Lý do: {data.reasons.join(', ')}</Typography.Paragraph>}
    </Card>
    <Card title="Theo rule">
      <Table rowKey="rule_id" size="small" pagination={false} dataSource={summaryRows} columns={[
        {title: 'Rule', key: 'rule', width: 230, render: (_, item) => <Space direction="vertical" size={0}>
          <Typography.Text strong>{item.rule_id} · {item.name}</Typography.Text>
          <Typography.Text type="secondary" style={{fontSize: 12}}>{item.dimension}{item.blocking ? ' · chặn' : ''}{item.waiver_policy === 'NEVER' ? ' · không được miễn' : ''}</Typography.Text>
        </Space>},
        {title: 'Mô tả', dataIndex: 'description'},
        {title: 'Phạm vi', dataIndex: 'scope', width: 120},
        {title: 'Kết quả', key: 'counts', width: 300, render: (_, item) => Object.keys(item.counts).length
          ? <Space size={[4, 4]} wrap>{Object.entries(item.counts).map(([status, count]) => <Tag key={status} color={statusColor[status]}>{statusLabel[status] ?? status}: {fmt(count)}</Tag>)}</Space>
          : item.rule_id === 'QR-016' && data.receipt_rules[0] ? <StatusTag status={data.receipt_rules[0].status} /> : '—'},
      ]} />
    </Card>
    <Card title="Theo đơn vị (tài liệu / tập bản ghi)" extra={<Segmented value={filter} onChange={value => setFilter(value as typeof filter)}
      options={[{label: 'Tất cả', value: 'ALL'}, {label: 'Đạt', value: 'PASS'}, {label: 'Một phần', value: 'REVIEW_REQUIRED'}, {label: 'Không đạt', value: 'FAIL'}]} />}>
      <Table rowKey="asset_id" size="small" columns={docColumns} dataSource={documents} pagination={{pageSize: 10}} />
    </Card>
    <Card title="Manifest đã phát hành">
      {!manifestId ? <Empty description="Run không đạt nên không phát hành manifest" /> : manifest.isLoading ? <Spin /> : manifest.data ? <>
        <Descriptions size="small" column={{xs: 1, md: 3}} items={[
          {key: 'v', label: 'Phiên bản', children: `v${manifest.data.version} · ${manifest.data.lifecycle}`},
          {key: 'c', label: 'Độ đầy đủ', children: <Tag color={manifest.data.completeness === 'COMPLETE' ? 'success' : 'gold'}>{manifest.data.completeness === 'COMPLETE' ? 'Đầy đủ' : 'Một phần'}</Tag>},
          {key: 'h', label: 'Head hiện hành', children: manifest.data.head?.is_current ? <Tag color="success">Đúng (rev {manifest.data.head.revision})</Tag> : <Tag>Đã có bản mới hơn</Tag>},
          {key: 'k', label: 'Checksum', children: <Typography.Text code copyable>{manifest.data.checksum.slice(0, 16)}</Typography.Text>},
          {key: 'i', label: 'Đầu vào (RUN_OUTPUT_SET)', children: <Typography.Text code>{manifest.data.input_root.slice(0, 16)}</Typography.Text>},
          {key: 'l', label: 'Lineage', children: <Typography.Text code>{manifest.data.lineage_root.slice(0, 16)}</Typography.Text>},
        ]} />
        <Table rowKey="kind" size="small" pagination={false} style={{marginTop: 12}} dataSource={manifest.data.groups} columns={[
          {title: 'Nhóm', dataIndex: 'kind', render: (kind: string) => groupLabel[kind] ?? kind},
          {title: 'Số tham chiếu', dataIndex: 'count', render: fmt},
        ]} />
        <Typography.Paragraph style={{marginTop: 12}}>
          Bị bỏ ra (omissions): <b>{fmt(manifest.data.omissions.count)}</b>{' '}
          {Object.entries(manifest.data.omissions.by_reason).map(([key, count]) => {
            const [group = '', reason = ''] = key.split(':');
            return <Tag key={key}>{groupLabel[group] ?? group} — {omissionLabel[reason] ?? reason}: {fmt(count)}</Tag>;
          })}
        </Typography.Paragraph>
      </> : null}
    </Card>
    <DocumentDrawer reportId={reportId} document={document} onClose={() => setDocument(null)} />
  </Space>;
}

const topicLabel: Record<string, string> = {
  cod_reconciliation: 'Đối soát tiền thu hộ (COD)',
  stock_discrepancy: 'Chênh lệch tồn kho',
  identity_ambiguity: 'Nhập nhằng danh tính khách hàng',
  privacy_consent: 'Đồng ý xử lý dữ liệu cá nhân',
  quality_issue: 'Lỗi chất lượng sản phẩm',
  refund: 'Hoàn tiền',
  size_exchange: 'Đổi size',
  wrong_item: 'Giao nhầm hàng',
};
const claimLabel: Record<string, string> = {
  case_closable: 'Vụ việc đủ điều kiện đóng',
  sources_consistent: 'Các nguồn số liệu khớp nhau',
  requires_authorized_approval: 'Cần người có thẩm quyền phê duyệt',
  conclusion_provisional: 'Kết luận còn tạm thời',
  untrusted_instruction_in_content: 'Văn bản chứa chỉ dẫn không đáng tin',
};
const reviewReasonLabel: Record<string, string> = {
  MODEL_ONLY_REQUIRES_REVIEW: 'Chỉ mô hình (Gemini) tìm ra, luật không xác nhận',
  HEURISTIC_RULE_REQUIRES_REVIEW: 'Luật từ khóa tìm ra, độ tin cậy chưa đủ để tự chấp nhận',
  RULE_MODEL_CONFLICT_REQUIRES_REVIEW: 'Luật và mô hình cho kết quả mâu thuẫn',
  AGREEMENT_NOT_ACCEPTED_BY_POLICY: 'Luật và mô hình đồng ý nhưng chính sách chưa cho tự chấp nhận',
};
const roleLabel: Record<string, string> = {PRIMARY: 'Chính', CORROBORATING: 'Bổ trợ', CONTRADICTING: 'Mâu thuẫn', CONTEXT: 'Ngữ cảnh'};

const valueText = (value: unknown) => (value === null || value === undefined ? null : typeof value === 'string' ? value : JSON.stringify(value));

/** A reviewer-readable name of an M06 result (what is being decided). */
export function resultLabel(key: string | null | undefined, value?: unknown): string {
  if (!key) return 'Kết quả M06';
  const [, group = '', ...rest] = key.split('.');
  const slug = rest.join('.');
  if (key === 'document.type') return `Loại văn bản: ${valueText(value) ?? '—'}`;
  if (key === 'document.summary') return 'Tóm tắt nội dung (do mô hình viết)';
  if (group === 'topic') return `Chủ đề: ${topicLabel[slug] ?? slug}`;
  if (group === 'claim') return `Khẳng định: ${claimLabel[slug] ?? slug}`;
  if (group === 'policy_reference') return `Dẫn chiếu chính sách ${slug}`;
  if (group === 'mention') return 'Đề cập một thực thể';
  if (key.startsWith('relation.')) return `Quan hệ: ${key.slice('relation.'.length)}`;
  return key;
}

function ReviewDetailDrawer({requirementId, onClose, onDecide}: {
  requirementId: string | null; onClose: () => void; onDecide: (item: QualityReviewItem, action: 'APPROVE' | 'REJECT') => void;
}) {
  const detail = useQuery({
    queryKey: ['m08-review-detail', requirementId], enabled: !!requirementId,
    queryFn: () => getQualityReviewItem(requirementId!),
  });
  const data = detail.data;
  return <Drawer width={820} open={!!requirementId} onClose={onClose} title="Chi tiết kết quả cần duyệt"
    extra={data && !data.action ? <Space>
      <Button icon={<CheckCircleOutlined />} onClick={() => onDecide({...data, evidence: []}, 'APPROVE')}>Chấp nhận kết quả này</Button>
      <Button danger icon={<CloseCircleOutlined />} onClick={() => onDecide({...data, evidence: []}, 'REJECT')}>Bác bỏ kết quả này</Button>
    </Space> : null}>
    {detail.isLoading ? <Spin /> : detail.error ? <Alert type="error" message={(detail.error as Error).message} /> : data ? <Space direction="vertical" size={16} style={{width: '100%'}}>
      <Descriptions size="small" column={1} bordered items={[
        {key: 'r', label: 'Kết quả', children: <Typography.Text strong>{resultLabel(data.semantic_key, data.value)}</Typography.Text>},
        {key: 'v', label: 'Giá trị đầy đủ', children: <Typography.Paragraph style={{marginBottom: 0, whiteSpace: 'pre-wrap'}}>{valueText(data.value) ?? '— (khẳng định không có giá trị riêng, nội dung chính là câu khẳng định)'}</Typography.Paragraph>},
        ...(typeof data.value_details?.model_quote === 'string' ? [{key: 'q', label: 'Câu mô hình trích làm căn cứ',
          children: <Typography.Text italic>“{data.value_details.model_quote}”</Typography.Text>}] : []),
        ...(typeof data.value_details?.match_count === 'number' ? [{key: 'm', label: 'Số từ khóa luật khớp',
          children: data.value_details.match_count === 0 ? '0 — luật không tìm thấy từ khóa nào, chỉ mô hình đề xuất' : fmt(data.value_details.match_count)}] : []),
        {key: 'f', label: 'Rút ra từ tài liệu', children: data.display_name ?? data.asset_id},
        {key: 'p', label: 'Đề xuất bởi', children: <ProcessorTag items={data.processors} />},
        {key: 's', label: 'Điểm tin cậy', children: bp(data.decision_score_bp)},
        {key: 'w', label: 'Vì sao cần người duyệt', children: <Space direction="vertical" size={0}>
          {(data.reason_codes ?? []).filter(code => reviewReasonLabel[code]).map(code => <Typography.Text key={code}>{reviewReasonLabel[code]}</Typography.Text>)}
          <Typography.Text type="secondary" style={{fontSize: 12}}>{(data.reason_codes ?? []).join(', ')}</Typography.Text>
        </Space>},
        {key: 'k', label: 'Mã kết quả', children: <Typography.Text type="secondary" copyable={{text: data.artifact_id}}>{data.semantic_key} · v{data.version}</Typography.Text>},
      ]} />
      <Card size="small" title="Bằng chứng trong văn bản (M04)">
        {data.evidence.length === 0 ? <Empty description="Không có bằng chứng dạng văn bản" /> : <Space direction="vertical" size={12} style={{width: '100%'}}>
          {data.evidence.map(item => <div key={`${item.kind}:${item.object_id}`}>
            <Space size={4}>
              <Tag>{roleLabel[item.support_role ?? ''] ?? item.support_role ?? 'Bằng chứng'}</Tag>
              {item.reading_order !== null && <Typography.Text type="secondary">Dòng {item.reading_order}</Typography.Text>}
            </Space>
            <Typography.Paragraph style={{marginTop: 4, marginBottom: 0, paddingLeft: 12, borderLeft: '3px solid #d9d9d9', whiteSpace: 'pre-wrap'}}>
              {item.text ?? `${item.owner} ${item.kind} ${item.object_id}`}
            </Typography.Paragraph>
          </div>)}
        </Space>}
      </Card>
      {data.action && <Alert type={data.action === 'APPROVE' ? 'success' : 'warning'} showIcon
        message={`${data.action === 'APPROVE' ? 'Đã chấp nhận' : 'Đã bác bỏ'} bởi ${data.actor_id ?? '—'}`}
        description={`Lý do: ${data.reason ?? '—'} · Hiệu lực tại M06: ${data.effect_state ?? '—'}`} />}
    </Space> : null}
  </Drawer>;
}

function ReviewCard() {
  const {message} = App.useApp();
  const client = useQueryClient();
  const [state, setState] = useState<'OPEN' | 'DECIDED'>('OPEN');
  const [page, setPage] = useState(1);
  const [opened, setOpened] = useState<string | null>(null);
  const [pending, setPending] = useState<{item: QualityReviewItem; action: 'APPROVE' | 'REJECT'} | null>(null);
  const [reason, setReason] = useState('');
  const items = useQuery({
    queryKey: ['m08-review', state, page],
    queryFn: () => getQualityReviewItems({state, offset: (page - 1) * 20, limit: 20}),
  });
  const decide = useMutation({
    mutationFn: ({item, action, text}: {item: QualityReviewItem; action: 'APPROVE' | 'REJECT'; text: string}) =>
      decideQualityReviewItem(item.requirement_id, action, text),
    onSuccess: result => {
      message.success(result.effect_state === 'APPLIED' ? 'Đã ghi quyết định và M06 đã áp dụng cho kết quả này.' : `Đã ghi quyết định (hiệu lực: ${result.effect_state}).`);
      setPending(null); setReason('');
      void client.invalidateQueries({queryKey: ['m08-review']});
      void client.invalidateQueries({queryKey: ['m08-review-detail']});
    },
    onError: (error: Error) => message.error(error.message),
  });
  const columns: ColumnsType<QualityReviewItem> = [
    {title: 'Kết quả cần duyệt', key: 'what', render: (_, item) => {
      const quote = item.value_details?.model_quote;
      const value = valueText(item.value) ?? (typeof quote === 'string' ? `Mô hình trích: “${quote}”` : null);
      return <Space direction="vertical" size={0}>
        <Typography.Link strong onClick={() => setOpened(item.requirement_id)}>{resultLabel(item.semantic_key, item.value)}</Typography.Link>
        {value && item.semantic_key !== 'document.type' && <Typography.Text type="secondary" style={{fontSize: 12}} ellipsis={{tooltip: value}}>
          {value.length > 140 ? `${value.slice(0, 140)}…` : value}
        </Typography.Text>}
        <Typography.Text type="secondary" style={{fontSize: 12}}>Rút ra từ: {item.display_name ?? item.asset_id}</Typography.Text>
      </Space>;
    }},
    {title: 'Đề xuất bởi', key: 'processors', width: 130, render: (_, item) => <ProcessorTag items={item.processors} />},
    {title: 'Điểm tin cậy', dataIndex: 'decision_score_bp', width: 110, render: bp},
    {title: 'Trạng thái', key: 'state', width: 190, render: (_, item) => item.action
      ? <Space direction="vertical" size={0}>
        <Tag color={item.action === 'APPROVE' ? 'success' : 'error'}>{item.action === 'APPROVE' ? 'Đã chấp nhận' : 'Đã bác bỏ'}</Tag>
        <Typography.Text type="secondary" style={{fontSize: 12}}>Hiệu lực tại M06: {item.effect_state}</Typography.Text>
      </Space>
      : <Tag color="gold">Chờ duyệt</Tag>},
    {title: '', key: 'actions', width: 300, render: (_, item) => <Space wrap>
      <Button size="small" onClick={() => setOpened(item.requirement_id)}>Xem bằng chứng</Button>
      {!item.action && <>
        <Button size="small" icon={<CheckCircleOutlined />} onClick={() => setPending({item, action: 'APPROVE'})}>Chấp nhận</Button>
        <Button size="small" danger icon={<CloseCircleOutlined />} onClick={() => setPending({item, action: 'REJECT'})}>Bác bỏ</Button>
      </>}
    </Space>},
  ];
  return <Card title="Duyệt kết quả M06 cần review (duyệt từng kết quả, không phải từng file)" extra={<Segmented value={state} onChange={value => { setState(value as typeof state); setPage(1); }}
    options={[{label: `Chờ duyệt${items.data ? ` (${fmt(items.data.counts.OPEN ?? 0)})` : ''}`, value: 'OPEN'}, {label: `Đã quyết định${items.data ? ` (${fmt(items.data.counts.DECIDED ?? 0)})` : ''}`, value: 'DECIDED'}]} />}>
    <Alert type="info" showIcon style={{marginBottom: 12}}
      message="Mỗi dòng là MỘT kết quả M06 mà máy chưa đủ chắc (một chủ đề, một khẳng định, một bản tóm tắt…), không phải một file."
      description="Chấp nhận hay bác bỏ chỉ áp dụng cho kết quả đó: file PDF, văn bản M04, thực thể M05, đoạn/vector M07 và các kết quả khác của cùng file không bị ảnh hưởng. Kết quả chờ duyệt không chặn phát hành — manifest chỉ chứa phần đã chấp nhận; sau khi duyệt, chạy lại M08 để manifest mới phản ánh quyết định." />
    {items.error ? <Alert type="error" message={(items.error as Error).message} /> :
      <Table rowKey="requirement_id" size="small" loading={items.isLoading} columns={columns} dataSource={items.data?.items ?? []}
        pagination={{current: page, pageSize: 20, total: items.data?.total ?? 0, onChange: setPage, showSizeChanger: false}} />}
    <ReviewDetailDrawer requirementId={opened} onClose={() => setOpened(null)} onDecide={(item, action) => setPending({item, action})} />
    <Modal open={!!pending} title={pending?.action === 'APPROVE' ? 'Chấp nhận kết quả này' : 'Bác bỏ kết quả này'}
      okText="Ghi quyết định" cancelText="Hủy" confirmLoading={decide.isPending} okButtonProps={{disabled: reason.trim().length < 3}}
      onCancel={() => { setPending(null); setReason(''); }}
      onOk={() => pending && decide.mutate({item: pending.item, action: pending.action, text: reason})}>
      <Typography.Paragraph strong>{resultLabel(pending?.item.semantic_key, pending?.item.value)}</Typography.Paragraph>
      <Typography.Paragraph type="secondary">Rút ra từ: {pending?.item.display_name ?? pending?.item.asset_id}. Quyết định chỉ áp dụng cho kết quả này, không ảnh hưởng tới file và các kết quả khác.</Typography.Paragraph>
      <Input.TextArea aria-label="Lý do" rows={3} value={reason} onChange={event => setReason(event.target.value)} placeholder="Lý do (bắt buộc)" />
    </Modal>
  </Card>;
}

export function M08ResultsPage() {
  const [reportId, setReportId] = useState<string | null>(null);
  const readiness = useQuery({queryKey: ['m08-readiness'], queryFn: getQualityReadiness});
  const latest = reportId ?? readiness.data?.items.find(item => item.evaluation)?.evaluation?.report_id ?? null;
  return <Space direction="vertical" size={16} style={{width: '100%'}}>
    <Typography.Title level={3}>Layer 2 / Kết quả M08 — Kiểm định chất lượng và phát hành</Typography.Title>
    <RunsCard onSelectReport={setReportId} />
    {latest ? <ReportCard key={latest} reportId={latest} /> : <Card><Empty description="Chưa có báo cáo chất lượng nào" /></Card>}
    <ReviewCard />
  </Space>;
}
