import {useQuery} from '@tanstack/react-query';
import {Alert, Card, Col, Progress, Row, Space, Statistic, Table, Tag, Typography} from 'antd';
import {
  getEntityResolutionProgress,
  type EntityResolutionProgress,
  type EntityResolutionProgressRun,
  type EntityResolutionProgressStep,
} from '../../api/management';

const stateLabels: Record<EntityResolutionProgress['state'], {label: string; color: string}> = {
  NOT_STARTED: {label: 'Chưa bắt đầu', color: 'default'},
  WAITING_FOR_START: {label: 'Chờ mở lại M05', color: 'gold'},
  RUNNING: {label: 'Đang chạy', color: 'processing'},
  RUNNING_WITH_FAILURES: {label: 'Đang chạy · có bước lỗi', color: 'warning'},
  SUCCEEDED: {label: 'Hoàn tất', color: 'success'},
  FAILED: {label: 'Thất bại', color: 'error'},
};

const stepStateLabels: Record<string, {label: string; color: string}> = {
  SUCCEEDED: {label: 'Xong', color: 'green'},
  RUNNING: {label: 'Đang xử lý', color: 'processing'},
  PENDING: {label: 'Chưa bắt đầu', color: 'default'},
  DISPATCHED: {label: 'Đang chờ', color: 'default'},
  READY: {label: 'Đang chờ', color: 'default'},
  RETRY_WAIT: {label: 'Chờ thử lại', color: 'orange'},
  FAILED: {label: 'Lỗi', color: 'red'},
  QUARANTINED: {label: 'Cách ly', color: 'red'},
  BLOCKED: {label: 'Bị chặn', color: 'red'},
  CANCELLED: {label: 'Đã hủy', color: 'default'},
};

/** Why a collection produces no entities (declared by the M05 policy catalog). */
export const outOfScopeLabels: Record<string, string> = {
  ORDER_FACT_JOINED_BY_EXACT_ORDER_KEY: 'Dữ liệu giao dịch của đơn hàng (nối bằng mã đơn ở bước sau)',
  TRANSIENT_SESSION_NOT_IN_ENTITY_MODEL: 'Giỏ hàng tạm thời, không phải thực thể',
  CATALOG_REFERENCE_DATA_NOT_IN_ENTITY_MODEL: 'Dữ liệu danh mục / tham chiếu',
};

const number = new Intl.NumberFormat('vi-VN');
const format = (value: number | null | undefined) => (value === null || value === undefined ? '—' : number.format(value));

export function formatDuration(seconds: number | null | undefined) {
  if (seconds === null || seconds === undefined) return null;
  if (seconds < 60) return `${Math.max(1, Math.round(seconds))} giây`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} phút`;
  return `${Math.floor(minutes / 60)} giờ ${minutes % 60} phút`;
}

function StepTag({state}: {state: string}) {
  const meta = stepStateLabels[state] ?? {label: state, color: 'default'};
  return <Tag color={meta.color}>{meta.label}</Tag>;
}

function SourceProgress({run}: {run: EntityResolutionProgressRun}) {
  const {summary} = run;
  const status = summary.failed ? 'exception' : summary.succeeded === summary.steps ? 'success' : 'active';
  const running = run.running_steps.map(item => item.asset_display_name).join(', ');
  return <div className="m05-source-progress">
    <Space style={{justifyContent: 'space-between', width: '100%'}} wrap>
      <Typography.Text strong>{run.source_display_name ?? run.source_id ?? run.run_id}</Typography.Text>
      <Typography.Text type="secondary">
        {format(summary.succeeded)}/{format(summary.steps)} bước · {format(run.workload_done)}/{format(run.workload_total)} bản ghi M04 · {format(run.members)} hồ sơ thành viên
      </Typography.Text>
    </Space>
    <Progress percent={run.percent} status={status} />
    <Typography.Text type="secondary">
      {running ? <>Đang xử lý: <Typography.Text>{running}</Typography.Text></> : summary.succeeded === summary.steps ? 'Đã xử lý xong nguồn này' : summary.queued ? `${format(summary.queued)} bước đang chờ worker M05` : `${format(summary.not_started)} bước chưa bắt đầu — cần mở lại M05 ở bảng phía trên`}
      {run.estimate?.queued_behind_other_sources ? ' · đang xếp hàng sau nguồn khác (worker M05 xử lý tuần tự từng bước)' : null}
      {formatDuration(run.estimate?.remaining_seconds) ? ` · còn khoảng ${formatDuration(run.estimate?.remaining_seconds)}` : null}
      {summary.failed ? <Typography.Text type="danger"> · {format(summary.failed)} bước lỗi</Typography.Text> : null}
    </Typography.Text>
  </div>;
}

function StepTable({runs}: {runs: EntityResolutionProgressRun[]}) {
  const rows = runs.flatMap(run => run.steps.map(step => ({...step, source: run.source_display_name ?? run.source_id ?? ''})));
  return <Table<EntityResolutionProgressStep & {source: string}>
    rowKey="step_run_id"
    size="small"
    dataSource={rows}
    pagination={{pageSize: 10, showSizeChanger: false}}
    columns={[
      {title: 'Nguồn', dataIndex: 'source', width: 160},
      {title: 'Asset', dataIndex: 'asset_display_name', render: (value: string) => <Typography.Text>{value}</Typography.Text>},
      {title: 'Trạng thái', dataIndex: 'state', width: 130, render: (value: string) => <StepTag state={value} />},
      {title: 'Bản ghi M04', dataIndex: 'workload_outputs', width: 120, align: 'right', render: (value: number | null) => format(value)},
      {title: 'Hồ sơ thành viên', dataIndex: 'members', width: 140, align: 'right', render: (value: number | null) => format(value)},
      {
        title: 'Ghi chú',
        render: (_: unknown, row) => row.error_message
          ? <Typography.Text type="danger">{row.error_message}</Typography.Text>
          : Object.keys(row.out_of_scope).length
            ? <Typography.Text type="secondary">Ngoài phạm vi ER: {Object.keys(row.out_of_scope).map(key => outOfScopeLabels[key] ?? key).join('; ')}</Typography.Text>
            : null,
      },
    ]}
  />;
}

export function EntityResolutionProgressPanel() {
  const query = useQuery({
    queryKey: ['layer2', 'entity-resolution', 'progress'],
    queryFn: getEntityResolutionProgress,
    refetchInterval: data => (data.state.data && ['RUNNING', 'RUNNING_WITH_FAILURES'].includes(data.state.data.state) ? 10_000 : 30_000),
  });
  const data = query.data;
  if (query.error) return <Alert type="error" showIcon title="Không đọc được tiến độ Entity Resolution" description={(query.error as Error).message} />;
  if (!data) return <Card loading title="Tiến độ Entity Resolution (M05)" />;
  if (data.state === 'NOT_STARTED') {
    return <Card title="Tiến độ Entity Resolution (M05)"><Typography.Text type="secondary">Chưa có cohort nào được bắt đầu. Chọn các nguồn ở trên rồi bấm Bắt đầu.</Typography.Text></Card>;
  }
  const state = stateLabels[data.state];
  const remaining = formatDuration(data.estimate.remaining_seconds);
  const totals = data.totals;
  const outOfScope = Object.entries(data.out_of_scope);
  return <Card
    title="Tiến độ Entity Resolution (M05)"
    extra={<Space><Tag color={state.color}>{state.label}</Tag>{query.isFetching ? <Typography.Text type="secondary">đang cập nhật…</Typography.Text> : null}</Space>}
  >
    <Row gutter={[24, 16]} align="middle">
      <Col xs={24} md={6} style={{textAlign: 'center'}}>
        <Progress type="dashboard" percent={data.percent} status={data.state === 'FAILED' ? 'exception' : data.state === 'SUCCEEDED' ? 'success' : 'active'} />
        <div><Typography.Text strong>{format(data.steps.succeeded)}/{format(data.steps.steps)} bước hoàn tất</Typography.Text></div>
        <Typography.Text type="secondary">
          {data.steps.running ? `${format(data.steps.running)} đang chạy · ` : ''}{format(data.steps.queued)} đang chờ{data.steps.not_started ? ` · ${format(data.steps.not_started)} chưa bắt đầu` : ''}{data.steps.failed ? ` · ${format(data.steps.failed)} lỗi` : ''}
        </Typography.Text>
        <div style={{marginTop: 8}}>
          <Typography.Text type="secondary">
            {data.state === 'SUCCEEDED'
              ? 'Đã hoàn tất tất cả các bước'
              : data.state === 'WAITING_FOR_START'
                ? 'Còn bước chưa chạy: chọn nguồn ở bảng trên và bấm Bắt đầu'
                : remaining && data.estimate.partial
                  ? `Ước tính còn ít nhất ${remaining} (chưa đo được tốc độ: ${(data.estimate.unknown_sources ?? []).join(', ')})`
                  : remaining
                    ? `Ước tính còn khoảng ${remaining}`
                    : 'Đang đo tốc độ để ước tính thời gian…'}
          </Typography.Text>
        </div>
      </Col>
      <Col xs={24} md={18}>
        <Space orientation="vertical" style={{width: '100%'}} size="middle">
          {data.runs.map(run => <SourceProgress key={run.run_id} run={run} />)}
        </Space>
      </Col>
    </Row>
    <Row gutter={[16, 16]} style={{marginTop: 16}}>
      <Col xs={12} md={4}><Statistic title="Hồ sơ thành viên" value={totals.members ?? '—'} groupSeparator="." /></Col>
      <Col xs={12} md={4}><Statistic title="Thực thể" value={totals.entities ?? '—'} groupSeparator="." /></Col>
      <Col xs={12} md={4}><Statistic title="Cặp ứng viên" value={totals.candidates ?? '—'} groupSeparator="." /></Col>
      <Col xs={12} md={4}><Statistic title="Quyết định" value={totals.decisions ?? '—'} groupSeparator="." /></Col>
      <Col xs={12} md={4}><Statistic title="Quan hệ" value={totals.relations ?? '—'} groupSeparator="." /></Col>
      <Col xs={12} md={4}><Statistic title="Cần review" value={totals.review_requirements ?? '—'} groupSeparator="." styles={totals.review_requirements ? {content: {color: '#d46b08'}} : undefined} /></Col>
    </Row>
    {outOfScope.length > 0 && <Alert
      style={{marginTop: 16}}
      type="info"
      showIcon
      title="Bản ghi ngoài phạm vi Entity Resolution"
      description={<ul style={{margin: 0, paddingLeft: 18}}>{outOfScope.map(([key, count]) => <li key={key}>{outOfScopeLabels[key] ?? key}: {format(count)} bản ghi</li>)}</ul>}
    />}
    <Typography.Title level={5} style={{marginTop: 16}}>Chi tiết từng bước</Typography.Title>
    <StepTable runs={data.runs} />
  </Card>;
}
