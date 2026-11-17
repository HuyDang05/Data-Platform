import {ExperimentOutlined, FileTextOutlined, PlayCircleOutlined, ProfileOutlined} from '@ant-design/icons';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, App, Button, Card, Checkbox, Col, Descriptions, Empty, Pagination, Progress, Row, Segmented, Select, Space, Statistic, Table, Tag, Typography} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {
  getM06Artifacts, getSemanticProgress, getSemanticReadiness, getSemanticSummary, startSemanticEnrichment,
  type M06ArtifactItem, type SemanticProgress, type SemanticReadinessItem, type SemanticSummary,
} from '../../../api/management';
import {fmt} from '../m05/components';

export const artifactKindMeta: Record<string, {label: string; color: string; help: string}> = {
  SEMANTIC_METADATA: {label: 'Siêu dữ liệu', color: 'blue', help: 'Loại tài liệu, chủ đề hồ sơ'},
  ENRICHMENT_VALUE: {label: 'Giá trị làm giàu', color: 'cyan', help: 'Số đơn, số ticket, phút phản hồi…'},
  ENTITY_MENTION: {label: 'Nhắc thực thể', color: 'purple', help: 'Mã/SĐT/email trong PDF và liên kết M05'},
  SEMANTIC_CLAIM: {label: 'Nhận định', color: 'magenta', help: 'Câu khẳng định rút từ văn bản'},
  RELATIONSHIP_CLAIM: {label: 'Quan hệ', color: 'geekblue', help: 'Quan hệ M05 và tham chiếu chính sách'},
  DERIVED_ASSESSMENT: {label: 'Đánh giá suy diễn', color: 'gold', help: 'Đúng/vi phạm SLA theo chính sách'},
};

export const dispositionMeta: Record<string, {label: string; color: string}> = {
  ACCEPTED: {label: 'Chấp nhận tự động', color: 'green'},
  REVIEW_REQUIRED: {label: 'Cần người duyệt', color: 'orange'},
  REJECTED: {label: 'Bị loại', color: 'red'},
  SUPERSEDED: {label: 'Đã thay thế', color: 'default'},
};

const startModeLabel: Record<string, string> = {
  OPEN_GATE: 'Mở cổng M06 của run hiện tại',
  EXTEND_RUN: 'Mở rộng run đã xong (tái dùng M02–M05)',
};

const blockingLabel: Record<string, string> = {
  ENTITY_RESOLUTION_NOT_CONFIGURED: 'Run không có bước M05',
  ENTITY_RESOLUTION_INCOMPLETE: 'M05 chưa hoàn tất',
  SEMANTIC_ENRICHMENT_STARTED: 'M06 đang chạy',
  SEMANTIC_ENRICHMENT_COMPLETED: 'M06 đã hoàn tất',
  RUN_NOT_ELIGIBLE: 'Run không đủ điều kiện',
};

const stateMeta: Record<SemanticProgress['state'], {label: string; color: string}> = {
  NOT_STARTED: {label: 'Chưa bắt đầu', color: 'default'},
  WAITING_FOR_START: {label: 'Chờ mở cổng', color: 'gold'},
  RUNNING: {label: 'Đang chạy', color: 'processing'},
  RUNNING_WITH_FAILURES: {label: 'Đang chạy, có bước lỗi', color: 'warning'},
  SUCCEEDED: {label: 'Hoàn tất', color: 'success'},
  FAILED: {label: 'Thất bại', color: 'error'},
};

function StartCard() {
  const {message} = App.useApp();
  const cache = useQueryClient();
  const [selected, setSelected] = useState<string[]>([]);
  const query = useQuery({queryKey: ['layer2', 'm06', 'readiness'], queryFn: getSemanticReadiness, refetchInterval: 10_000});
  const launch = useMutation({
    mutationFn: () => startSemanticEnrichment(selected),
    onSuccess: result => {
      setSelected([]);
      void message.success(`Đã mở M06: ${result.dispatched_steps} bước được gửi đi${result.extended.length ? `, ${result.extended.length} run được mở rộng` : ''}`);
      void cache.invalidateQueries({queryKey: ['layer2']});
    },
  });
  const rows = query.data?.items ?? [];
  const columns: ColumnsType<SemanticReadinessItem> = [
    {title: 'Chọn', width: 72, render: (_, row) => <Checkbox aria-label={`Chọn ${row.source_display_name ?? row.run_id}`} disabled={!row.ready} checked={selected.includes(row.run_id)} onChange={event => setSelected(current => event.target.checked ? [...current, row.run_id] : current.filter(item => item !== row.run_id))} />},
    {title: 'Nguồn', render: (_, row) => <Space orientation="vertical" size={0}><Typography.Text strong>{row.source_display_name ?? row.source_id ?? '—'}</Typography.Text><Typography.Text type="secondary">{row.policy_id}</Typography.Text></Space>},
    {title: 'M05', render: (_, row) => <Progress size="small" aria-label={`Tiến độ M05 của ${row.source_display_name ?? row.run_id}`} percent={row.m05_total ? Math.round(row.m05_succeeded * 100 / row.m05_total) : 0} format={() => `${row.m05_succeeded}/${row.m05_total}`} />},
    {title: 'M06', render: (_, row) => row.m06_total ? `${fmt(row.m06_succeeded)}/${fmt(row.m06_total)}` : '—'},
    {title: 'Trạng thái', render: (_, row) => row.ready
      ? <Tag color="green">{startModeLabel[row.start_mode ?? ''] ?? 'Sẵn sàng'}</Tag>
      : <Tag color={row.blocking_reason === 'SEMANTIC_ENRICHMENT_COMPLETED' ? 'success' : 'default'}>{blockingLabel[row.blocking_reason ?? ''] ?? row.blocking_reason}</Tag>},
  ];
  return <Card title={<Space><PlayCircleOutlined />Khởi chạy Semantic Enrichment</Space>} extra={<Tag color="blue">{query.data?.mode ?? 'RULE_ONLY'}</Tag>}>
    <Typography.Paragraph>
      M06 đọc toàn bộ đồ thị M05 (khách hàng, đơn, ticket, mention PDF và quan hệ giữa chúng) cùng bản ghi M04, rồi rút ra siêu dữ liệu, giá trị làm giàu, nhận định và đánh giá. Vì cần đồ thị trọn vẹn, M06 chỉ mở khi M05 của nguồn đã xong. Với run M01–M05 đã hoàn tất, hệ thống tạo một lần chạy mở rộng tái dùng mọi kết quả M02–M05 đã commit — không phải chạy lại từ đầu.
    </Typography.Paragraph>
    {query.data && !query.data.available && <Alert type="warning" showIcon title="Runtime M06 chưa được cấu hình" description="Khởi động lại API và worker sau khi cập nhật mã để nạp M06." style={{marginBottom: 12}} />}
    {query.error && <Alert type="error" showIcon title="Không đọc được trạng thái M06" description={(query.error as Error).message} style={{marginBottom: 12}} />}
    <Table<SemanticReadinessItem> rowKey="run_id" size="small" loading={query.isLoading} dataSource={rows} columns={columns} pagination={false} locale={{emptyText: 'Chưa có run nào'}} />
    <Button type="primary" loading={launch.isPending} disabled={!selected.length} onClick={() => launch.mutate()} style={{marginTop: 16}}>Bắt đầu Semantic Enrichment ({selected.length} nguồn)</Button>
    {launch.error && <Alert type="error" showIcon title="Không thể bắt đầu M06" description={(launch.error as Error).message} style={{marginTop: 12}} />}
  </Card>;
}

function ProgressCard({progress}: {progress: SemanticProgress}) {
  const meta = stateMeta[progress.state];
  const active = progress.runs.flatMap(run => run.steps.filter(step => step.state !== 'SUCCEEDED').map(step => ({...step, run: run.source_display_name})));
  return <Card title="Tiến độ M06" extra={<Tag color={meta.color}>{meta.label}</Tag>}>
    <Progress aria-label="Tiến độ M06 toàn cohort" percent={progress.percent} status={progress.state === 'FAILED' ? 'exception' : progress.state === 'SUCCEEDED' ? 'success' : 'active'} format={() => `${fmt(progress.steps.succeeded)}/${fmt(progress.steps.steps)} bước`} />
    <Space wrap style={{marginTop: 8}}>
      {progress.runs.map(run => <Tag key={run.run_id}>{run.source_display_name}: {run.percent}%</Tag>)}
      {progress.steps.failed > 0 && <Tag color="red">{fmt(progress.steps.failed)} bước lỗi</Tag>}
    </Space>
    {active.length > 0 && <Table size="small" style={{marginTop: 12}} rowKey="step_run_id" pagination={{pageSize: 8}} dataSource={active} columns={[
      {title: 'Nguồn', dataIndex: 'run'},
      {title: 'Tài sản', dataIndex: 'asset_display_name'},
      {title: 'Trạng thái', dataIndex: 'state', render: (value: string) => <Tag>{value}</Tag>},
      {title: 'Lỗi', dataIndex: 'error_message', render: (value: string | null) => value ?? ''},
    ]} />}
  </Card>;
}

function SummaryCards({summary}: {summary: SemanticSummary}) {
  const by = summary.by_disposition;
  return <>
    <Row gutter={[16, 16]}>
      <Col xs={12} xl={6}><Card><Statistic title="Artifact ngữ nghĩa" value={summary.artifacts} formatter={value => fmt(Number(value))} /></Card></Col>
      <Col xs={12} xl={6}><Card><Statistic title="Chấp nhận tự động (luật tất định)" value={by.ACCEPTED ?? 0} formatter={value => fmt(Number(value))} styles={{content: {color: '#389e0d'}}} /></Card></Col>
      <Col xs={12} xl={6}><Card><Statistic title="Cần người duyệt (luật heuristic)" value={by.REVIEW_REQUIRED ?? 0} formatter={value => fmt(Number(value))} styles={{content: {color: '#d46b08'}}} /></Card></Col>
      <Col xs={12} xl={6}><Card><Statistic title="Bị loại (sai schema/bằng chứng)" value={by.REJECTED ?? 0} formatter={value => fmt(Number(value))} /></Card></Col>
    </Row>
    <Row gutter={[16, 16]}>
      <Col xs={24} xl={12}><Card title="Theo loại artifact">
        <Table size="small" pagination={false} rowKey="kind" dataSource={Object.entries(summary.by_kind).map(([kind, count]) => ({kind, count}))} columns={[
          {title: 'Loại', dataIndex: 'kind', render: (value: string) => <Space><Tag color={artifactKindMeta[value]?.color}>{artifactKindMeta[value]?.label ?? value}</Tag><Typography.Text type="secondary">{artifactKindMeta[value]?.help}</Typography.Text></Space>},
          {title: 'Chấp nhận', render: (_: unknown, row: {kind: string}) => fmt(summary.by_kind_disposition[`${row.kind}:ACCEPTED`] ?? 0)},
          {title: 'Cần duyệt', render: (_: unknown, row: {kind: string}) => fmt(summary.by_kind_disposition[`${row.kind}:REVIEW_REQUIRED`] ?? 0)},
          {title: 'Tổng', dataIndex: 'count', align: 'right', render: (value: number) => fmt(value)},
        ]} />
      </Card></Col>
      <Col xs={24} xl={12}><Card title={<Space><ProfileOutlined />Bộ luật đang áp dụng</Space>}>
        {summary.policy ? <Descriptions size="small" column={1} items={[
          {key: 'id', label: 'Policy', children: <Typography.Text code>{summary.policy.object_id} v{summary.policy.version}</Typography.Text>},
          {key: 'checksum', label: 'Checksum', children: <Typography.Text code>{summary.policy.checksum.slice(0, 16)}…</Typography.Text>},
          {key: 'types', label: 'Loại tài liệu', children: <Space wrap>{summary.policy.document_types.map(item => <Tag key={item}>{item}</Tag>)}</Space>},
          {key: 'topics', label: 'Chủ đề (heuristic)', children: <Space wrap>{summary.policy.topics.map(item => <Tag key={item}>{item}</Tag>)}</Space>},
          {key: 'claims', label: 'Nhận định (heuristic)', children: <Space wrap>{summary.policy.claims.map(item => <Tag key={item}>{item}</Tag>)}</Space>},
          {key: 'sla', label: 'SLA phản hồi đầu (phút)', children: Object.entries(summary.policy.first_response_sla ?? {}).map(([key, value]) => `${key} ${value}`).join(' · ')},
        ]} /> : <Typography.Text type="secondary">Chưa có policy M06 được phê duyệt.</Typography.Text>}
      </Card></Col>
    </Row>
  </>;
}

function referenceLabel(reference: {label: string | null; object_id: string | null} | null) {
  if (!reference) return '—';
  return reference.label ?? (reference.object_id ? `${reference.object_id.slice(0, 12)}…` : '—');
}

function renderValue(row: M06ArtifactItem) {
  if (row.kind === 'RELATIONSHIP_CLAIM') return <Typography.Text>{row.details.relation_type} → {referenceLabel(row.object)}</Typography.Text>;
  if (row.kind === 'ENTITY_MENTION') return <Typography.Text>{row.details.mention_type} · {row.details.link_state === 'LINKED' ? <Tag color="green">Nối tới {referenceLabel(row.linked_entity)}</Tag> : <Tag>Chưa nối</Tag>}</Typography.Text>;
  if (row.kind === 'SEMANTIC_CLAIM') {
    const quote = row.value && typeof row.value === 'object' ? (row.value as {quote?: string}).quote : undefined;
    return <Space orientation="vertical" size={0}><Typography.Text>{row.details.predicate} = {row.details.polarity} ({row.details.modality})</Typography.Text>{quote && <Typography.Text type="secondary">“{quote}”</Typography.Text>}</Space>;
  }
  if (row.kind === 'DERIVED_ASSESSMENT') {
    const value = (row.value ?? {}) as {minutes?: number | null; priority?: string; threshold_minutes?: number | null};
    return <Typography.Text><Tag color={row.details.conclusion_code === 'BREACHED' ? 'red' : row.details.conclusion_code === 'WITHIN_SLA' ? 'green' : 'default'}>{row.details.conclusion_code}</Tag>{value.minutes ?? '—'} phút / ngưỡng {value.threshold_minutes ?? '—'} ({value.priority ?? '—'})</Typography.Text>;
  }
  if (row.value && typeof row.value === 'object' && 'value' in (row.value as object)) return <Typography.Text strong>{String((row.value as {value: unknown}).value)}</Typography.Text>;
  if (row.value !== null && row.value !== undefined) return <Typography.Text strong>{String(row.value)}</Typography.Text>;
  return <Typography.Text type="secondary">{row.details.value_state ?? '—'}</Typography.Text>;
}

function subjectCell(row: M06ArtifactItem) {
  const subject = row.subject;
  const label = referenceLabel(subject);
  if (subject.owner === 'L2-M05' && subject.object_kind === 'ENTITY_SNAPSHOT' && subject.object_id) {
    return <Link to={`/layer2/entities/${encodeURIComponent(subject.object_id)}`}>{label}</Link>;
  }
  return <Typography.Text>{label}</Typography.Text>;
}

function ArtifactBrowser({summary}: {summary: SemanticSummary}) {
  const [kind, setKind] = useState('');
  const [disposition, setDisposition] = useState('');
  const [key, setKey] = useState('');
  const [page, setPage] = useState(1);
  const pageSize = 20;
  const query = useQuery({
    queryKey: ['layer2', 'm06', 'artifacts', kind, disposition, key, page],
    queryFn: () => getM06Artifacts({kind: kind || undefined, disposition: disposition || undefined, key: key || undefined, offset: (page - 1) * pageSize, limit: pageSize}),
  });
  const columns: ColumnsType<M06ArtifactItem> = [
    {title: 'Loại', width: 150, render: (_, row) => <Tag color={artifactKindMeta[row.kind]?.color}>{artifactKindMeta[row.kind]?.label ?? row.kind}</Tag>},
    {title: 'Khóa ngữ nghĩa', dataIndex: 'semantic_key', render: (value: string, row) => <Space orientation="vertical" size={0}><Typography.Text code>{value}</Typography.Text>{row.version > 1 && <Typography.Text type="secondary">phiên bản {row.version}</Typography.Text>}</Space>},
    {title: 'Đối tượng', render: (_, row) => subjectCell(row)},
    {title: 'Giá trị / nội dung', render: (_, row) => renderValue(row)},
    {title: 'Kết luận máy', width: 190, render: (_, row) => <Space orientation="vertical" size={0}><Tag color={dispositionMeta[row.disposition]?.color}>{dispositionMeta[row.disposition]?.label ?? row.disposition}</Tag><Typography.Text type="secondary">điểm {fmt(row.score_bp)} · {row.calibration_state === 'CALIBRATED' ? 'luật tất định' : 'heuristic'}</Typography.Text></Space>},
  ];
  const keyOptions = [{value: '', label: 'Mọi khóa'}, ...Object.keys(summary.by_semantic_key).map(item => ({value: item, label: `${item} (${fmt(summary.by_semantic_key[item])})`}))];
  return <Space orientation="vertical" style={{width: '100%'}}>
    <Space wrap>
      <Segmented value={kind} onChange={value => { setKind(String(value)); setPage(1); }} options={[{value: '', label: 'Tất cả'}, ...Object.keys(artifactKindMeta).map(item => ({value: item, label: artifactKindMeta[item]!.label}))]} />
      <Select style={{minWidth: 200}} aria-label="Lọc kết luận" value={disposition} onChange={value => { setDisposition(value); setPage(1); }} options={[{value: '', label: 'Mọi kết luận'}, ...Object.keys(dispositionMeta).filter(item => item !== 'SUPERSEDED').map(item => ({value: item, label: dispositionMeta[item]!.label}))]} />
      <Select style={{minWidth: 280}} aria-label="Lọc khóa ngữ nghĩa" value={key} onChange={value => { setKey(value); setPage(1); }} options={keyOptions} />
    </Space>
    {query.error && <Alert type="error" showIcon title="Không đọc được artifact" description={(query.error as Error).message} />}
    <Table<M06ArtifactItem>
      rowKey="artifact_id" size="middle" loading={query.isLoading} dataSource={query.data?.items ?? []} columns={columns} pagination={false}
      locale={{emptyText: <Empty description="Chưa có artifact phù hợp" />}}
      expandable={{expandedRowRender: row => <Descriptions size="small" column={1} items={[
        {key: 'reasons', label: 'Mã lý do', children: <Space wrap>{row.reason_codes.map(code => <Tag key={code}>{code}</Tag>)}</Space>},
        {key: 'evidence', label: `Bằng chứng (${row.evidence_count})`, children: <Space orientation="vertical" size={0}>{row.evidence.map(item => <Typography.Text key={`${item.owner}-${item.object_id}`} type="secondary">{item.support_role} · {item.owner}/{item.kind} · {item.object_id?.slice(0, 16)}…</Typography.Text>)}</Space>},
        {key: 'id', label: 'Artifact', children: <Typography.Text code>{row.artifact_id}</Typography.Text>},
      ]} />}}
    />
    <Pagination current={page} pageSize={pageSize} total={query.data?.total ?? 0} showSizeChanger={false} showTotal={total => `${fmt(total)} artifact`} onChange={setPage} />
  </Space>;
}

export function M06ResultsPage() {
  const progress = useQuery({
    queryKey: ['layer2', 'm06', 'progress'], queryFn: getSemanticProgress,
    refetchInterval: data => (['RUNNING', 'RUNNING_WITH_FAILURES'].includes(data.state.data?.state ?? '') ? 5_000 : 30_000),
  });
  const summary = useQuery({queryKey: ['layer2', 'm06', 'summary'], queryFn: getSemanticSummary, refetchInterval: 30_000});
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div>
      <Typography.Text className="eyebrow">LAYER 2 · M06 · SEMANTIC ENRICHMENT</Typography.Text>
      <Typography.Title level={1}>Làm giàu ngữ nghĩa</Typography.Title>
      <Typography.Paragraph>M05 trả lời “ai là ai, cái gì nối với cái gì”. M06 đọc nội dung để trả lời “nói về chuyện gì, khẳng định điều gì, có đúng chính sách không”, và gắn mọi kết quả vào các nút của đồ thị M05 kèm bằng chứng truy vết được.</Typography.Paragraph>
    </div><Space><ExperimentOutlined /><Typography.Text type="secondary">Chế độ RULE_ONLY · chưa dùng LLM</Typography.Text></Space></div>
    <StartCard />
    {progress.data && progress.data.state !== 'NOT_STARTED' && <ProgressCard progress={progress.data} />}
    {summary.error && <Alert type="info" showIcon title="Chưa có kết quả M06" description={(summary.error as Error).message} />}
    {summary.data && <>
      <SummaryCards summary={summary.data} />
      <Card title={<Space><FileTextOutlined />Artifact ngữ nghĩa</Space>}>
        <ArtifactBrowser summary={summary.data} />
      </Card>
    </>}
  </div>;
}
