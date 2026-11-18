import {ExperimentOutlined, FileTextOutlined, PlayCircleOutlined, ProfileOutlined} from '@ant-design/icons';
import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, App, Button, Card, Checkbox, Col, Descriptions, Empty, Pagination, Progress, Row, Segmented, Select, Space, Statistic, Table, Tag, Typography} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {
  getM06Artifacts, getSemanticProgress, getSemanticReadiness, getSemanticSummary, startSemanticEnrichment,
  type M06ArtifactItem, type SemanticModelInfo, type SemanticProgress, type SemanticReadinessItem, type SemanticSummary,
} from '../../../api/management';
import {fmt} from '../m05/components';
import {ProfileDrawer, ProfileSearchCard, type ProfileTarget} from './ProfilePanel';
import {artifactKindMeta, dispositionMeta, processorLabel, referenceLabel, renderValue} from './shared';

export {artifactKindMeta, dispositionMeta, tierMeta} from './shared';

function ModelBanner({model}: {model?: SemanticModelInfo}) {
  if (!model || model.status === 'DISABLED') {
    return <Alert type="info" showIcon title="M06 đang chạy RULE_ONLY (chưa cấu hình model)" description="Mọi kết quả đến từ luật. Cấu hình Gemini để model đọc các tài liệu PDF cần đọc hiểu." style={{marginBottom: 12}} />;
  }
  if (model.status === 'KEY_MISSING') {
    return <Alert type="warning" showIcon title={`Đã chọn ${model.model ?? 'model'} nhưng chưa đọc được API key`} description="Kiểm tra DATA_PLATFORM_M06_MODEL_API_KEY_FILE (file phải nằm trong DATA_PLATFORM_SECRET_ROOT) rồi khởi động lại. Trong lúc đó M06 chạy RULE_ONLY." style={{marginBottom: 12}} />;
  }
  return <Alert type="success" showIcon title={`Model ${model.model} đã sẵn sàng (${model.mode})`} description={`Model chỉ được gọi cho tài liệu PDF cần đọc hiểu; giới hạn ${model.requests_per_minute ?? '—'} lời gọi/phút, ${model.daily_request_limit ?? '—'} lời gọi/ngày. Câu trả lời được lưu cache nên chạy lại không tốn quota.`} style={{marginBottom: 12}} />;
}

const startModeLabel: Record<string, string> = {
  OPEN_GATE: 'Mở cổng M06 của run hiện tại',
  EXTEND_RUN: 'Mở rộng run đã xong (tái dùng M02–M05)',
  RERUN_M06: 'Chạy lại M06 (tài liệu đã đọc dùng cache, bổ sung phần thiếu)',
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
  const refresh = useMutation({
    mutationFn: () => startSemanticEnrichment(selected, {refreshEntityResolution: true}),
    onSuccess: result => {
      setSelected([]);
      void message.success(`Đang chạy lại M05: ${result.dispatched_steps} bước. Khi M05 xong, bấm “Bắt đầu Semantic Enrichment” để chạy M06.`);
      void cache.invalidateQueries({queryKey: ['layer2']});
    },
  });
  const rows = query.data?.items ?? [];
  const chosen = rows.filter(row => selected.includes(row.run_id));
  const canStart = chosen.length > 0 && chosen.every(row => row.ready);
  const canRefresh = chosen.length > 0 && chosen.every(row => row.can_refresh_m05);
  const columns: ColumnsType<SemanticReadinessItem> = [
    {title: 'Chọn', width: 72, render: (_, row) => <Checkbox aria-label={`Chọn ${row.source_display_name ?? row.run_id}`} disabled={!row.ready && !row.can_refresh_m05} checked={selected.includes(row.run_id)} onChange={event => setSelected(current => event.target.checked ? [...current, row.run_id] : current.filter(item => item !== row.run_id))} />},
    {title: 'Nguồn', render: (_, row) => <Space orientation="vertical" size={0}><Typography.Text strong>{row.source_display_name ?? row.source_id ?? '—'}</Typography.Text><Typography.Text type="secondary">{row.policy_id}</Typography.Text></Space>},
    {title: 'M05', render: (_, row) => <Progress size="small" aria-label={`Tiến độ M05 của ${row.source_display_name ?? row.run_id}`} percent={row.m05_total ? Math.round(row.m05_succeeded * 100 / row.m05_total) : 0} format={() => `${row.m05_succeeded}/${row.m05_total}`} />},
    {title: 'M06', render: (_, row) => row.m06_total ? `${fmt(row.m06_succeeded)}/${fmt(row.m06_total)}` : '—'},
    {title: 'Trạng thái', render: (_, row) => row.ready
      ? <Tag color="green">{startModeLabel[row.start_mode ?? ''] ?? 'Sẵn sàng'}</Tag>
      : <Tag color={row.blocking_reason === 'SEMANTIC_ENRICHMENT_COMPLETED' ? 'success' : 'default'}>{blockingLabel[row.blocking_reason ?? ''] ?? row.blocking_reason}</Tag>},
  ];
  return <Card title={<Space><PlayCircleOutlined />Khởi chạy Semantic Enrichment</Space>} extra={<Tag color="blue">{query.data?.mode ?? 'RULE_ONLY'}</Tag>}>
    <ModelBanner model={query.data?.model} />
    <Typography.Paragraph>
      M06 đọc toàn bộ đồ thị M05 (khách hàng, đơn, ticket, mention PDF và quan hệ giữa chúng) cùng bản ghi M04, rồi rút ra siêu dữ liệu, giá trị làm giàu, nhận định và đánh giá. Vì cần đồ thị trọn vẹn, M06 chỉ mở khi M05 của nguồn đã xong. Với run M01–M05 đã hoàn tất, hệ thống tạo một lần chạy mở rộng tái dùng mọi kết quả M02–M05 đã commit — không phải chạy lại từ đầu.
    </Typography.Paragraph>
    {query.data && !query.data.available && <Alert type="warning" showIcon title="Runtime M06 chưa được cấu hình" description="Khởi động lại API và worker sau khi cập nhật mã để nạp M06." style={{marginBottom: 12}} />}
    {query.error && <Alert type="error" showIcon title="Không đọc được trạng thái M06" description={(query.error as Error).message} style={{marginBottom: 12}} />}
    <Table<SemanticReadinessItem> rowKey="run_id" size="small" loading={query.isLoading} dataSource={rows} columns={columns} pagination={false} locale={{emptyText: 'Chưa có run nào'}} />
    <Space wrap style={{marginTop: 16}}>
      <Button type="primary" loading={launch.isPending} disabled={!canStart} onClick={() => launch.mutate()}>Bắt đầu Semantic Enrichment ({selected.length} nguồn)</Button>
      <Button loading={refresh.isPending} disabled={!canRefresh} onClick={() => refresh.mutate()}>Chạy lại M05 + M06 (áp dụng luật M05 mới)</Button>
    </Space>
    <Typography.Paragraph type="secondary" style={{marginTop: 8, marginBottom: 0}}>
      “Chạy lại M05 + M06” dùng khi luật nối thực thể của M05 thay đổi (ví dụ bí danh mã QH-ORD-2026-000097 ↔ QH-ORD-0000097): M02–M04 được tái dùng, M05 chạy lại cho nguồn đã chọn, sau đó mở M06 như bình thường. Model không bị gọi lại cho tài liệu đã đọc (dùng cache).
    </Typography.Paragraph>
    {launch.error && <Alert type="error" showIcon title="Không thể bắt đầu M06" description={(launch.error as Error).message} style={{marginTop: 12}} />}
    {refresh.error && <Alert type="error" showIcon title="Không thể chạy lại M05" description={(refresh.error as Error).message} style={{marginTop: 12}} />}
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
      {progress.model?.usage && progress.model.status === 'CONFIGURED' && <Tag color="purple">
        {progress.model.model}: {fmt(progress.model.usage.calls ?? 0)} lời gọi · {fmt(progress.model.usage.cache_hits ?? 0)} dùng cache · {fmt((progress.model.usage.skipped_budget ?? 0) + (progress.model.usage.skipped_circuit ?? 0))} bỏ qua (quota) · {fmt(progress.model.usage.failures ?? 0)} lỗi · {fmt((progress.model.usage.input_tokens ?? 0) + (progress.model.usage.output_tokens ?? 0))} token
      </Tag>}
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

function subjectCell(row: M06ArtifactItem, onOpen: (target: ProfileTarget) => void) {
  const subject = row.subject;
  const label = referenceLabel(subject);
  if (subject.owner === 'L2-M05' && subject.object_kind === 'ENTITY_SNAPSHOT' && subject.object_id) {
    const id = subject.object_id;
    return <Space size={4} wrap>
      <Button type="link" style={{padding: 0}} onClick={() => onOpen({kind: 'ENTITY', id})}>{label}</Button>
      <Link to={`/layer2/entities/${encodeURIComponent(id)}`}>(M05)</Link>
    </Space>;
  }
  return <Typography.Text>{label}</Typography.Text>;
}

function ArtifactBrowser({summary, onOpen}: {summary: SemanticSummary; onOpen: (target: ProfileTarget) => void}) {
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
    {title: 'Đối tượng', render: (_, row) => subjectCell(row, onOpen)},
    {title: 'Giá trị / nội dung', render: (_, row) => renderValue(row)},
    {title: 'Nguồn', width: 120, render: (_, row) => processorLabel(row.processors)},
    {title: 'Kết luận máy', width: 190, render: (_, row) => <Space orientation="vertical" size={0}><Tag color={dispositionMeta[row.disposition]?.color}>{dispositionMeta[row.disposition]?.label ?? row.disposition}</Tag><Typography.Text type="secondary">điểm {fmt(row.score_bp)} · {row.calibration_state === 'CALIBRATED' ? 'đủ tin cậy' : 'chưa đủ tin cậy'}</Typography.Text></Space>},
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
  const [profile, setProfile] = useState<ProfileTarget | null>(null);
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div>
      <Typography.Text className="eyebrow">LAYER 2 · M06 · SEMANTIC ENRICHMENT</Typography.Text>
      <Typography.Title level={1}>Làm giàu ngữ nghĩa</Typography.Title>
      <Typography.Paragraph>M05 trả lời “ai là ai, cái gì nối với cái gì”. M06 đọc nội dung để trả lời “nói về chuyện gì, khẳng định điều gì, có đúng chính sách không”, và gắn mọi kết quả vào các nút của đồ thị M05 kèm bằng chứng truy vết được.</Typography.Paragraph>
    </div><Space><ExperimentOutlined /><Typography.Text type="secondary">{summary.data?.model?.status === 'CONFIGURED' ? `Luật + ${summary.data.model.model} (chỉ cho PDF cần đọc hiểu)` : 'Chế độ RULE_ONLY'}</Typography.Text></Space></div>
    <StartCard />
    {progress.data && progress.data.state !== 'NOT_STARTED' && <ProgressCard progress={progress.data} />}
    {summary.error && <Alert type="info" showIcon title="Chưa có kết quả M06" description={(summary.error as Error).message} />}
    {summary.data && <>
      <ProfileSearchCard onOpen={setProfile} />
      <SummaryCards summary={summary.data} />
      <Card title={<Space><FileTextOutlined />Artifact ngữ nghĩa</Space>}>
        <ArtifactBrowser summary={summary.data} onOpen={setProfile} />
      </Card>
    </>}
    <ProfileDrawer target={profile} onClose={() => setProfile(null)} onOpen={setProfile} />
  </div>;
}
