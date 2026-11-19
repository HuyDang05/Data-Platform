import {CheckCircleOutlined, CloseCircleOutlined, PlayCircleOutlined, ReloadOutlined, SafetyCertificateOutlined} from '@ant-design/icons';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {
  Alert, App, Button, Card, Col, Descriptions, Drawer, Empty, Input, Modal, Row, Segmented, Space, Spin, Statistic,
  Table, Tag, Tooltip, Typography,
} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useState} from 'react';
import {
  decideQualityReviewItem, getM08Manifest, getM08Report, getQualityDocumentResults, getQualityReadiness,
  getQualityReviewItems, startQualityReview,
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
  NO_DOCUMENTS: 'Không có tài liệu',
  CHUNKING_NOT_CONFIGURED: 'Run chưa có M07',
  CHUNKING_INCOMPLETE: 'M07 chưa hoàn tất',
  QUALITY_STARTED: 'M08 đang chạy',
  RUN_NOT_ELIGIBLE: 'Run chưa đủ điều kiện',
};
const groupLabel: Record<string, string> = {
  NORMALIZED_TEXT: 'Văn bản chuẩn hóa (M04)',
  ENTITY_RESOLUTION: 'Hợp nhất thực thể (M05)',
  SEMANTIC_ARTIFACTS: 'Kết quả ngữ nghĩa đã chấp nhận (M06)',
  CHUNK_SETS: 'Bộ đoạn (M07)',
  EMBEDDING_SETS: 'Chỉ mục A/B (M07)',
};
const omissionLabel: Record<string, string> = {
  REVIEW_PENDING: 'chờ duyệt',
  DOCUMENT_QUALITY_FAILED: 'tài liệu không đạt',
};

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
  const readiness = useQuery({queryKey: ['m08-readiness'], queryFn: getQualityReadiness, refetchInterval: 10_000});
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
    {title: 'Nguồn / run', key: 'run', render: (_, item) => <Space direction="vertical" size={0}>
      <Typography.Text strong>{item.source_display_name ?? '—'}</Typography.Text>
      <Typography.Text type="secondary" copyable={{text: item.run_id}}>{item.run_id.slice(0, 8)} · {item.policy_id}</Typography.Text>
    </Space>},
    {title: 'Tài liệu', dataIndex: 'documents', render: fmt},
    {title: 'M07', key: 'm07', render: (_, item) => `${fmt(item.m07_succeeded)}/${fmt(item.m07_total)}`},
    {title: 'Bước M08', key: 'm08', render: (_, item) => item.m08_state ? <Tooltip title={item.m08_reason}><Tag>{item.m08_state}</Tag></Tooltip> : '—'},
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
      {key: 'c', label: 'Số đoạn', children: fmt(document.chunks)},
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
    {title: 'Tài liệu', key: 'name', render: (_, item) => <Typography.Text>{item.display_name ?? item.asset_id}</Typography.Text>},
    {title: 'Điểm', dataIndex: 'score_bp', width: 100, sorter: (a, b) => a.score_bp - b.score_bp, render: bp},
    {title: 'Cổng', dataIndex: 'gate', width: 190, render: (gate: QualityGate) => <GateTag gate={gate} />},
    {title: 'Rule chưa đạt', dataIndex: 'failed_rules', render: (items: string[], item) => items.length
      ? <Space size={[4, 4]} wrap>{items.map(rule => <Tag key={rule} color={statusColor[item.statuses[rule] ?? '']}>{rule}</Tag>)}</Space> : '—'},
    {title: 'M06 chờ duyệt', key: 'pending', width: 120, render: (_, item) => fmt(item.semantic?.pending ?? 0)},
    {title: '', key: 'open', width: 90, render: (_, item) => <Button size="small" onClick={() => setDocument(item)}>Chi tiết</Button>},
  ];
  return <Space direction="vertical" size={16} style={{width: '100%'}}>
    <Card title={<Space><SafetyCertificateOutlined />Báo cáo chất lượng <Typography.Text type="secondary" copyable={{text: data.report_id}}>{data.report_id.slice(0, 12)}</Typography.Text></Space>}>
      <Row gutter={16}>
        <Col xs={12} md={4}><Statistic title="Kết luận" valueRender={() => <GateTag gate={data.gate} />} /></Col>
        <Col xs={12} md={4}><Statistic title="Điểm nội dung (thấp nhất)" value={bp(data.content_score_bp)} /></Col>
        <Col xs={12} md={4}><Statistic title="Điểm trung bình" value={bp(data.mean_score_bp)} /></Col>
        <Col xs={12} md={4}><Statistic title="Tài liệu đạt" value={`${fmt(data.document_gates.PASS ?? 0)} / ${fmt(data.documents.length)}`} /></Col>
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
    <Card title="Theo tài liệu" extra={<Segmented value={filter} onChange={value => setFilter(value as typeof filter)}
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

function ReviewCard() {
  const {message} = App.useApp();
  const client = useQueryClient();
  const [state, setState] = useState<'OPEN' | 'DECIDED'>('OPEN');
  const [page, setPage] = useState(1);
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
      message.success(result.effect_state === 'APPLIED' ? 'Đã ghi quyết định và M06 đã áp dụng.' : `Đã ghi quyết định (hiệu lực: ${result.effect_state}).`);
      setPending(null); setReason('');
      void client.invalidateQueries({queryKey: ['m08-review']});
    },
    onError: (error: Error) => message.error(error.message),
  });
  const columns: ColumnsType<QualityReviewItem> = [
    {title: 'Tài liệu', key: 'doc', render: (_, item) => item.display_name ?? item.asset_id},
    {title: 'Kết quả M06', key: 'what', render: (_, item) => <Space direction="vertical" size={0}>
      <Typography.Text>{item.semantic_key ?? item.artifact_kind}</Typography.Text>
      <Typography.Text type="secondary" style={{fontSize: 12}}>{item.artifact_kind} · {(item.reason_codes ?? []).join(', ')}</Typography.Text>
    </Space>},
    {title: 'Điểm tin cậy', dataIndex: 'decision_score_bp', width: 110, render: bp},
    {title: 'Trạng thái', key: 'state', width: 200, render: (_, item) => item.action
      ? <Space direction="vertical" size={0}>
        <Tag color={item.action === 'APPROVE' ? 'success' : 'error'}>{item.action === 'APPROVE' ? 'Đã chấp nhận' : 'Đã bác bỏ'}</Tag>
        <Typography.Text type="secondary" style={{fontSize: 12}}>Hiệu lực tại M06: {item.effect_state}</Typography.Text>
      </Space>
      : <Tag color="gold">Chờ duyệt</Tag>},
    {title: '', key: 'actions', width: 200, render: (_, item) => item.action ? null : <Space>
      <Button size="small" icon={<CheckCircleOutlined />} onClick={() => setPending({item, action: 'APPROVE'})}>Chấp nhận</Button>
      <Button size="small" danger icon={<CloseCircleOutlined />} onClick={() => setPending({item, action: 'REJECT'})}>Bác bỏ</Button>
    </Space>},
  ];
  return <Card title="Duyệt kết quả M06 cần review" extra={<Segmented value={state} onChange={value => { setState(value as typeof state); setPage(1); }}
    options={[{label: `Chờ duyệt${items.data ? ` (${fmt(items.data.counts.OPEN ?? 0)})` : ''}`, value: 'OPEN'}, {label: `Đã quyết định${items.data ? ` (${fmt(items.data.counts.DECIDED ?? 0)})` : ''}`, value: 'DECIDED'}]} />}>
    <Typography.Paragraph type="secondary">
      Mục chờ duyệt không làm hỏng phát hành: manifest chỉ chứa phần đã chấp nhận và liệt kê mục chờ duyệt ở phần omissions. Sau khi duyệt, bấm "Chạy lại M08" để manifest mới phản ánh quyết định.
    </Typography.Paragraph>
    {items.error ? <Alert type="error" message={(items.error as Error).message} /> :
      <Table rowKey="requirement_id" size="small" loading={items.isLoading} columns={columns} dataSource={items.data?.items ?? []}
        pagination={{current: page, pageSize: 20, total: items.data?.total ?? 0, onChange: setPage, showSizeChanger: false}} />}
    <Modal open={!!pending} title={pending?.action === 'APPROVE' ? 'Chấp nhận kết quả M06' : 'Bác bỏ kết quả M06'}
      okText="Ghi quyết định" cancelText="Hủy" confirmLoading={decide.isPending} okButtonProps={{disabled: reason.trim().length < 3}}
      onCancel={() => { setPending(null); setReason(''); }}
      onOk={() => pending && decide.mutate({item: pending.item, action: pending.action, text: reason})}>
      <Typography.Paragraph>{pending?.item.semantic_key} — {pending?.item.display_name}</Typography.Paragraph>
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
