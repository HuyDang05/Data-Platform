import {CopyOutlined, DatabaseOutlined, FileTextOutlined, LeftOutlined, ReloadOutlined, RightOutlined} from '@ant-design/icons';
import {keepPreviousData, useQuery} from '@tanstack/react-query';
import {Alert, App, Button, Card, Col, Descriptions, Drawer, Empty, Progress, Row, Select, Space, Statistic, Switch, Table, Tabs, Tag, Tooltip, Typography} from 'antd';
import type {ColumnsType} from 'antd/es/table';
import {useMemo, useState} from 'react';
import type {ReactNode} from 'react';
import {useSearchParams} from 'react-router-dom';
import {getLayer2RunAssets, getLayer2RunOutputsByModule, getLayer2Runs, getM04Observations, getM04OutputPage, getM04OutputSummary} from '../../api/management';
import {formatM04Value, reviewReasonHelp, reviewReasonLabel} from './m04OutputModel';
import type {M04Element, M04Field, M04FieldSummary, M04Output, M04OutputPage, M04ReviewReason, M04Summary} from './m04OutputModel';
import type {Layer2Artifact, Layer2Asset} from './model';
import {ShortId, StatusTag} from './Layer2Ui';

const stateMeta: Record<string, {label: string; color: string; help: string}> = {
  VALID: {label: 'Hợp lệ', color: 'success', help: 'Giá trị đã được chuẩn hóa thành kiểu canonical.'},
  MISSING: {label: 'Thiếu', color: 'default', help: 'Trường không có trong bản ghi nguồn (theo mapping policy).'},
  EXPLICIT_NULL: {label: 'Null', color: 'purple', help: 'Nguồn ghi rõ giá trị null.'},
  EMPTY: {label: 'Rỗng', color: 'gold', help: 'Chuỗi/collection rỗng hoặc chỉ có khoảng trắng.'},
  UNKNOWN: {label: 'Không xác định', color: 'default', help: 'Không thể xác định giá trị theo policy.'},
  INVALID: {label: 'Không hợp lệ', color: 'error', help: 'Giá trị nguồn sai định dạng hoặc nằm ngoài tập giá trị policy cho phép.'},
  REDACTED: {label: 'Đã che', color: 'blue', help: 'Giá trị nhạy cảm đã được che.'},
};
const completenessMeta: Record<string, {label: string; color: string}> = {
  COMPLETE: {label: 'Đầy đủ', color: 'success'},
  REVIEW_REQUIRED: {label: 'Cần review', color: 'gold'},
};
const outputKindLabel: Record<string, string> = {
  NORMALIZED_RECORD: 'Bản ghi chuẩn hóa (MongoDB)',
  NORMALIZED_ARTIFACT: 'Tài liệu chuẩn hóa (PDF/văn bản)',
};
const dataKindLabel = (kind?: string | null) => kind === 'MONGODB_DOCUMENTS' ? 'MongoDB collection' : kind === 'FILE_BYTES' ? 'Tệp tài liệu' : (kind ?? 'Không rõ');
const formatDate = (value?: string | null) => value ? new Date(value).toLocaleString('vi-VN') : '—';
const percent = (ratio: number) => Math.round(ratio * 1000) / 10;

function FieldStateTag({state}: {state: string}) {
  const meta = stateMeta[state] ?? {label: state, color: 'default', help: 'Trạng thái trường M04.'};
  return <Tooltip title={`${meta.help} Mã: ${state}`}><Tag color={meta.color}>{meta.label}</Tag></Tooltip>;
}

function CompletenessTag({value}: {value: string}) {
  const meta = completenessMeta[value] ?? {label: value, color: 'default'};
  return <Tag color={meta.color}>{meta.label}</Tag>;
}

const reasonColor = (code: string) => code.startsWith('DUPLICATE_') ? 'purple' : code === 'UNMAPPED_ENUM' ? 'orange' : code === 'UNMAPPED_FIELD' ? 'gold' : 'red';

function ReviewReasonTag({reason}: {reason: M04ReviewReason}) {
  return <Tooltip title={reviewReasonHelp(reason)}><Tag color={reasonColor(reason.code)}>{reviewReasonLabel(reason)}</Tag></Tooltip>;
}

/** Specific review status: “Đầy đủ”, or one tag per concrete review reason. */
function ReviewStatus({output}: {output: M04Output}) {
  if (output.completeness !== 'REVIEW_REQUIRED') {
    const primary = (output.duplicate_group_ids ?? []).length > 0;
    return primary
      ? <Tooltip title="Bản gốc (đến trước) của một nhóm trùng; các bản lặp phía sau mang nhãn “Bản lặp của …”."><Tag color="success">Đầy đủ</Tag></Tooltip>
      : <CompletenessTag value={output.completeness} />;
  }
  if (!output.review_reasons.length) return <CompletenessTag value={output.completeness} />;
  return <Space size={[0, 4]} wrap>{output.review_reasons.map((reason, index) => <ReviewReasonTag key={`${reason.code}-${reason.canonical_path ?? ''}-${index}`} reason={reason} />)}</Space>;
}

const reviewSummaryText = (output: M04Output) =>
  output.completeness !== 'REVIEW_REQUIRED' ? '' : ` — ${output.review_reasons.map(reviewReasonLabel).join('; ') || 'cần review'}`;

function FieldValue({field}: {field: M04Field}) {
  if (field.state !== 'VALID') return <FieldStateTag state={field.state} />;
  const text = formatM04Value(field.display_value);
  return <Tooltip title={`Kiểu ${field.value_kind ?? '—'}`}><Typography.Text ellipsis style={{maxWidth: 260}}>{text}</Typography.Text></Tooltip>;
}

function JsonBlock({value}: {value: unknown}) {
  const {message} = App.useApp();
  const text = useMemo(() => JSON.stringify(value, null, 2), [value]);
  return <div className="m04-json">
    <Button size="small" icon={<CopyOutlined />} onClick={() => {void navigator.clipboard.writeText(text).then(() => message.success('Đã sao chép JSON'));}}>Sao chép JSON</Button>
    <pre>{text}</pre>
  </div>;
}

const changeMeta: Record<string, {label: string; color: string; help: string}> = {
  UNCHANGED: {label: 'Giữ nguyên', color: 'default', help: 'Giá trị sau M04 giống hệt giá trị gốc.'},
  TRANSFORMED: {label: 'Đã chuẩn hóa', color: 'blue', help: 'M04 đã đổi định dạng/kiểu (ví dụ thêm đơn vị tiền tệ, chuẩn E.164, chuẩn UTC, NFC, cắt khoảng trắng).'},
  ABSENT_IN_SOURCE: {label: 'Không có trong nguồn', color: 'default', help: 'Bản ghi gốc không có trường này → MISSING.'},
  INVALID: {label: 'Bị đánh không hợp lệ', color: 'error', help: 'Giá trị gốc sai định dạng hoặc nằm ngoài tập giá trị policy cho phép; M04 không đoán giá trị.'},
  EXPLICIT_NULL: {label: 'Null giữ nguyên', color: 'purple', help: 'Nguồn ghi null; M04 giữ trạng thái null.'},
  EMPTY: {label: 'Rỗng', color: 'gold', help: 'Nguồn là chuỗi/mảng rỗng.'},
  WHITESPACE: {label: 'Chỉ khác khoảng trắng', color: 'blue', help: 'Nội dung chữ giữ nguyên; M04 chỉ cắt/gộp khoảng trắng, xuống dòng.'},
  UNICODE: {label: 'Chuẩn Unicode NFC', color: 'blue', help: 'Ký tự có dấu được chuẩn về dạng NFC; nhìn giống nhau nhưng mã khác.'},
  UNICODE_AND_WHITESPACE: {label: 'NFC + khoảng trắng', color: 'blue', help: 'Chuẩn Unicode NFC và cắt/gộp khoảng trắng.'},
  CONTENT: {label: 'Nội dung khác', color: 'orange', help: 'Văn bản khác về nội dung.'},
};

function ChangeTag({change}: {change?: string | null}) {
  if (!change) return <Tag>—</Tag>;
  const meta = changeMeta[change] ?? {label: change, color: 'default', help: change};
  return <Tooltip title={meta.help}><Tag color={meta.color}>{meta.label}</Tag></Tooltip>;
}

/** Make whitespace visible so a trimmed newline is not an invisible change. */
function VisibleText({text}: {text: string}) {
  return <span className="m04-visible-text">{text.replace(/\n/g, '↵\n').replace(/\t/g, '→')}</span>;
}

function SourceValue({field}: {field: M04Field}) {
  if (!field.source_present) return <Typography.Text type="secondary">(không có)</Typography.Text>;
  if (field.source_value === null || field.source_value === undefined) return <Typography.Text type="secondary">null</Typography.Text>;
  return <Typography.Text>{formatM04Value(field.source_value)}</Typography.Text>;
}

function FieldTable({fields}: {fields: M04Field[]}) {
  const withSource = fields.some(field => field.change !== undefined);
  const columns: ColumnsType<M04Field> = [
    {title: 'Trường chuẩn (canonical path)', dataIndex: 'canonical_path', render: value => <Typography.Text code>{String(value)}</Typography.Text>},
    ...(withSource ? [
      {title: 'Giá trị gốc (trước M04)', key: 'source', render: (_: unknown, row: M04Field) => <SourceValue field={row} />},
      {title: 'Kiểu gốc', dataIndex: 'source_type', render: (value: unknown) => value ? <Tag>{String(value)}</Tag> : '—'},
    ] : []),
    {title: withSource ? 'Giá trị sau M04' : 'Giá trị chuẩn hóa', render: (_, row) => row.state === 'VALID' ? <Typography.Text>{formatM04Value(row.display_value)}</Typography.Text> : <FieldStateTag state={row.state} />},
    {title: 'Kiểu canonical', dataIndex: 'value_kind', render: value => value ?? '—'},
    ...(withSource ? [{title: 'Thay đổi', key: 'change', render: (_: unknown, row: M04Field) => <ChangeTag change={row.change} />}] : [{title: 'Trạng thái', dataIndex: 'state', render: (value: unknown) => <FieldStateTag state={String(value)} />}]),
    {title: 'Trường nguồn', dataIndex: 'source_paths', render: (value: string[]) => value.map(item => <Tag key={item}>{item}</Tag>)},
    {title: 'Rule mapping', dataIndex: 'mapping_rule_id', render: value => value ?? '—'},
  ];
  return <Table rowKey="field_id" size="small" pagination={false} columns={columns} dataSource={fields} scroll={{x: 1100}} />;
}

function RecordCompare({page}: {page: M04OutputPage}) {
  const [index, setIndex] = useState(0);
  const [onlyChanged, setOnlyChanged] = useState(false);
  const output = page.items[Math.min(index, page.items.length - 1)];
  if (!output) return <Empty description="Không có output trên trang này" />;
  const fields = onlyChanged ? output.fields.filter(field => field.change !== 'UNCHANGED') : output.fields;
  const counts = output.fields.reduce<Record<string, number>>((acc, field) => {const key = field.change ?? '—'; acc[key] = (acc[key] ?? 0) + 1; return acc;}, {});
  return <Space orientation="vertical" size="middle" style={{width: '100%'}}>
    <Alert type="info" showIcon title="So sánh bản ghi trước và sau M04" description="Cột “Giá trị gốc” lấy trực tiếp từ envelope M02 (dữ liệu đọc từ MongoDB, chưa xử lý). Cột “Giá trị sau M04” là output chuẩn hóa. Cặp ghép theo source_record_id, không suy đoán." />
    <Space wrap>
      <Select style={{minWidth: 220}} value={Math.min(index, page.items.length - 1)} onChange={setIndex} aria-label="Chọn bản ghi để so sánh" options={page.items.map((item, itemIndex) => ({value: itemIndex, label: `Bản ghi #${item.position + 1}${reviewSummaryText(item)}`}))} />
      <Switch checked={onlyChanged} onChange={setOnlyChanged} aria-label="Chỉ hiện trường có thay đổi" /><span>Ẩn các trường giữ nguyên</span>
      {Object.entries(counts).map(([change, count]) => <span key={change}><ChangeTag change={change === '—' ? null : change} />{count}</span>)}
    </Space>
    {output.source_available === false && <Alert type="warning" showIcon title="Không tìm thấy bản ghi gốc M02 tương ứng" />}
    <FieldTable fields={fields} />
    <Row gutter={[12, 12]}>
      <Col xs={24} lg={12}><Card size="small" title="TRƯỚC — bản ghi gốc M02 (MongoDB)"><JsonBlock value={output.source_document ?? null} /></Card></Col>
      <Col xs={24} lg={12}><Card size="small" title="SAU — giá trị chuẩn hóa M04"><JsonBlock value={output.values ?? {}} /></Card></Col>
    </Row>
  </Space>;
}

function DocumentCompare({output}: {output: M04Output}) {
  const [onlyChanged, setOnlyChanged] = useState(false);
  const elements = (output.elements ?? []).filter(element => !onlyChanged || element.text_changed);
  const changed = (output.elements ?? []).filter(element => element.text_changed).length;
  return <Space orientation="vertical" size="middle" style={{width: '100%'}}>
    <Alert type="info" showIcon title="So sánh văn bản trước và sau M04" description="“Trước” là văn bản M03 trích xuất từ PDF (ký tự ↵ là xuống dòng, → là tab, để thấy được khoảng trắng). “Sau” là văn bản M04 đã chuẩn hóa. Ghép theo source_document_element_id." />
    <Space wrap><Switch checked={onlyChanged} onChange={setOnlyChanged} aria-label="Chỉ hiện element có thay đổi" /><span>Chỉ hiện element có thay đổi ({changed}/{output.elements?.length ?? 0})</span></Space>
    <Table rowKey="document_element_id" size="small" dataSource={elements} pagination={{pageSize: 50}} scroll={{x: 1000}} columns={[
      {title: '#', dataIndex: 'reading_order', width: 60},
      {title: 'Loại', width: 130, render: (_, row: M04Element) => <Space orientation="vertical" size={0}><Tag>{row.source_kind ?? '—'}</Tag><Typography.Text type="secondary">→ {row.element_kind}</Typography.Text></Space>},
      {title: 'TRƯỚC — văn bản M03', render: (_, row: M04Element) => row.source_text == null ? <Typography.Text type="secondary">(không có)</Typography.Text> : <VisibleText text={row.source_text} />},
      {title: 'SAU — văn bản M04', dataIndex: 'text', render: value => <VisibleText text={String(value)} />},
      {title: 'Thay đổi', width: 150, render: (_, row: M04Element) => <ChangeTag change={row.text_changed ? row.text_change_kind : 'UNCHANGED'} />},
    ]} />
  </Space>;
}

function RecordDrawer({output, onClose}: {output?: M04Output; onClose: () => void}) {
  return <Drawer title={output ? `Output #${output.position + 1}` : ''} size="large" open={!!output} onClose={onClose}>
    {output && <Space orientation="vertical" size="large" style={{width: '100%'}}>
      <Descriptions column={1} bordered size="small" items={[
        {key: 'output', label: 'Output ID', children: <ShortId value={output.output_id} label="output ID" />},
        ...(output.source_record_id ? [{key: 'source', label: 'Source record ID', children: <ShortId value={output.source_record_id} label="source record ID" />}] : []),
        ...(output.document_version_id ? [{key: 'document', label: 'Document version ID', children: <ShortId value={output.document_version_id} label="document version ID" />}] : []),
        {key: 'completeness', label: 'Trạng thái / lý do review', children: <ReviewStatus output={output} />},
        ...(output.rejected !== undefined ? [{key: 'rejected', label: 'Bị loại', children: output.rejected ? <Tag color="error">Có · {(output.rejection_codes ?? []).join(', ')}</Tag> : <Tag>Không</Tag>}] : []),
        ...(output.duplicate_group_ids ? [{key: 'duplicates', label: 'Nhóm nghi trùng', children: output.duplicate_group_ids.length ? output.duplicate_group_ids.map(item => <ShortId key={item} value={item} label="duplicate group" />) : 'Không'}] : []),
        {key: 'policy', label: 'Normalization policy', children: output.normalization_policy},
        {key: 'mapping', label: 'Mapping policy', children: output.mapping_policy},
        {key: 'input', label: 'Loại input', children: output.input_kind},
        {key: 'created', label: 'Thời điểm tạo', children: formatDate(output.created_at)},
        {key: 'checksum', label: 'Output checksum', children: <ShortId value={output.output_checksum} label="checksum" />},
      ]} />
      <Card size="small" title={`Các trường (${output.fields.length})`}><FieldTable fields={output.fields} /></Card>
      <Card size="small" title="JSON output chuẩn (NormalizedOutputV1)"><JsonBlock value={output.raw} /></Card>
    </Space>}
  </Drawer>;
}

function canonicalPaths(items: M04Output[]) {
  const paths: string[] = [];
  for (const item of items) for (const field of item.fields) if (!paths.includes(field.canonical_path)) paths.push(field.canonical_path);
  return paths;
}

function RecordTable({page, onOpen}: {page: M04OutputPage; onOpen: (output: M04Output) => void}) {
  const [onlyPopulated, setOnlyPopulated] = useState(false);
  const paths = useMemo(() => canonicalPaths(page.items), [page.items]);
  const populated = useMemo(() => new Set(page.items.flatMap(item => item.fields.filter(field => field.state === 'VALID').map(field => field.canonical_path))), [page.items]);
  const visible = onlyPopulated ? paths.filter(path => populated.has(path)) : paths;
  const columns: ColumnsType<M04Output> = [
    {title: '#', dataIndex: 'position', fixed: 'left', width: 70, render: value => Number(value) + 1},
    {title: 'Trạng thái / lý do', dataIndex: 'completeness', width: 260, render: (_, row) => <ReviewStatus output={row} />},
    ...visible.map(path => ({
      title: <Typography.Text code>{path}</Typography.Text>,
      key: path,
      render: (_: unknown, row: M04Output) => {
        const field = row.fields.find(item => item.canonical_path === path);
        return field ? <FieldValue field={field} /> : '—';
      },
    })),
    {title: 'Chi tiết', fixed: 'right', width: 110, render: (_, row) => <Button size="small" onClick={() => onOpen(row)}>Xem</Button>},
  ];
  return <Space orientation="vertical" style={{width: '100%'}}>
    <Space><Switch checked={onlyPopulated} onChange={setOnlyPopulated} aria-label="Chỉ hiện cột có dữ liệu" /><span>Chỉ hiện các cột có ít nhất một giá trị hợp lệ trên trang này ({populated.size}/{paths.length} cột)</span></Space>
    <Table rowKey="output_id" size="small" pagination={false} columns={columns} dataSource={page.items} scroll={{x: Math.max(900, 200 * visible.length)}} onRow={row => ({onDoubleClick: () => onOpen(row)})} />
  </Space>;
}

function PageSchema({items}: {items: M04Output[]}) {
  const rows = useMemo(() => {
    const byPath = new Map<string, {canonical_path: string; kinds: Set<string>; states: Record<string, number>; sources: Set<string>; rule: string | null; reason: string}>();
    const fields = items.flatMap(item => item.elements ? item.elements.flatMap(element => element.fields) : item.fields);
    for (const field of fields) {
      const entry = byPath.get(field.canonical_path) ?? {canonical_path: field.canonical_path, kinds: new Set<string>(), states: {}, sources: new Set<string>(), rule: field.mapping_rule_id, reason: field.transformation_reason};
      if (field.value_kind) entry.kinds.add(field.value_kind);
      entry.states[field.state] = (entry.states[field.state] ?? 0) + 1;
      field.source_paths.forEach(item => entry.sources.add(item));
      byPath.set(field.canonical_path, entry);
    }
    return [...byPath.values()];
  }, [items]);
  return <Space orientation="vertical" style={{width: '100%'}}>
    <Alert type="info" showIcon title="Định dạng output chuẩn của M04" description="Mỗi output là một NormalizedRecordV1 (MongoDB) hoặc NormalizedArtifactV1 (tài liệu). Mỗi trường có canonical path, trạng thái đóng (VALID/MISSING/INVALID/…), giá trị đã định kiểu và bằng chứng trỏ về trường nguồn. Bảng dưới đây tổng hợp trên các output đang tải ở trang này; dùng tab “Thống kê toàn batch” để xem toàn bộ." />
    <Table rowKey="canonical_path" size="small" pagination={false} dataSource={rows} scroll={{x: 900}} columns={[
      {title: 'Trường chuẩn', dataIndex: 'canonical_path', render: value => <Typography.Text code>{String(value)}</Typography.Text>},
      {title: 'Kiểu canonical', render: (_, row) => row.kinds.size ? [...row.kinds].map(kind => <Tag key={kind}>{kind}</Tag>) : '—'},
      {title: 'Trạng thái trên trang', render: (_, row) => <Space wrap>{Object.entries(row.states).map(([state, count]) => <span key={state}><FieldStateTag state={state} />{count}</span>)}</Space>},
      {title: 'Trường nguồn', render: (_, row) => [...row.sources].map(item => <Tag key={item}>{item}</Tag>)},
      {title: 'Rule mapping', dataIndex: 'rule', render: value => value ?? '—'},
      {title: 'Lý do biến đổi', dataIndex: 'reason'},
    ]} />
  </Space>;
}

function ReviewReasonSummary({data}: {data: M04Summary}) {
  if (!data.review_reasons.length) return <Alert type="success" showIcon title="Không có bản ghi nào cần review trong batch này" />;
  return <Card size="small" title="Lý do cần review (toàn batch)">
    <Table rowKey={row => `${row.code}|${row.path ?? ''}|${row.expected_type ?? ''}`} size="small" pagination={false} dataSource={data.review_reasons} scroll={{x: 800}} columns={[
      {title: 'Nhãn', render: (_, row) => <ReviewReasonTag reason={{code: row.code, canonical_path: row.path, expected_type: row.expected_type, related_source_id: row.code === 'DUPLICATE_REPLAY' ? '…' : null}} />},
      {title: 'Mã', dataIndex: 'code', render: value => <Typography.Text code>{String(value)}</Typography.Text>},
      {title: 'Số bản ghi', dataIndex: 'count', render: (value: number) => value.toLocaleString('vi-VN')},
      {title: 'Ví dụ (_id)', dataIndex: 'examples', render: (value: string[]) => value.length ? value.join(', ') : '—'},
    ]} />
  </Card>;
}

function BatchSummaryPanel({runId, artifactId, isDocument}: {runId: string; artifactId: string; isDocument: boolean}) {
  const [requested, setRequested] = useState(false);
  const query = useQuery({queryKey: ['layer2', 'm04-output', runId, artifactId, 'summary'], queryFn: () => getM04OutputSummary(runId, artifactId), enabled: requested, staleTime: Infinity});
  if (!requested) return <Empty description="Quét toàn bộ các trang M04 của batch này để tính tỷ lệ trường hợp lệ/thiếu/không hợp lệ. Batch lớn (vài chục nghìn bản ghi) có thể mất 10–40 giây."><Button type="primary" onClick={() => setRequested(true)}>Tính thống kê toàn batch</Button></Empty>;
  if (query.isLoading) return <Card loading title="Đang quét toàn bộ batch…" />;
  if (query.error) return <Alert type="error" showIcon title="Không tính được thống kê" description={(query.error as Error).message} />;
  const data = query.data;
  if (!data) return null;
  const columns: ColumnsType<M04FieldSummary> = [
    {title: 'Trường chuẩn', dataIndex: 'canonical_path', render: value => <Typography.Text code>{String(value)}</Typography.Text>},
    {title: 'Tỷ lệ hợp lệ', dataIndex: 'valid_ratio', width: 200, sorter: (a, b) => a.valid_ratio - b.valid_ratio, render: (value: number, row) => <Tooltip title={`${row.valid}/${row.total}`}><Progress percent={percent(value)} size="small" status={value === 0 ? 'exception' : value < 1 ? 'normal' : 'success'} /></Tooltip>},
    {title: 'Phân bố trạng thái', dataIndex: 'state_counts', render: (value: Record<string, number>) => <Space wrap>{Object.entries(value).map(([state, count]) => <span key={state}><FieldStateTag state={state} />{count.toLocaleString('vi-VN')}</span>)}</Space>},
    {title: 'Kiểu', dataIndex: 'value_kinds', render: (value: Record<string, number>) => Object.keys(value).map(kind => <Tag key={kind}>{kind}</Tag>)},
    {title: 'Trường nguồn', dataIndex: 'source_paths', render: (value: string[]) => value.map(item => <Tag key={item}>{item}</Tag>)},
    {title: 'Giá trị mẫu', dataIndex: 'sample_value', render: value => value == null ? '—' : <Typography.Text ellipsis style={{maxWidth: 220}}>{formatM04Value(value)}</Typography.Text>},
  ];
  const noValid = data.fields.filter(field => field.valid === 0).length;
  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <Row gutter={[12, 12]}>
      <Col xs={12} md={6}><Card size="small"><Statistic title="Tổng output" value={data.output_count} /></Card></Col>
      {isDocument
        ? <><Col xs={12} md={6}><Card size="small"><Statistic title="Tổng element" value={data.element_count} /></Card></Col><Col xs={12} md={6}><Card size="small"><Statistic title="Số ký tự văn bản" value={data.text_characters} /></Card></Col><Col xs={12} md={6}><Card size="small"><Statistic title="Loại element" value={Object.entries(data.element_kinds).map(([kind, count]) => `${kind}: ${count}`).join(' · ') || '—'} valueStyle={{fontSize: 14}} /></Card></Col></>
        : <><Col xs={12} md={6}><Card size="small"><Statistic title="Bị loại (rejected)" value={data.rejected} /></Card></Col><Col xs={12} md={6}><Card size="small"><Statistic title="Thuộc nhóm nghi trùng" value={data.duplicate_flagged} /></Card></Col><Col xs={12} md={6}><Card size="small"><Statistic title="Trường không có giá trị hợp lệ nào" value={noValid} suffix={`/ ${data.fields.length}`} /></Card></Col></>}
    </Row>
    <Space wrap>Mức đầy đủ: {Object.entries(data.completeness).map(([value, count]) => <span key={value}><CompletenessTag value={value} />{count.toLocaleString('vi-VN')}</span>)}{data.duplicate_primary > 0 && <Typography.Text type="secondary">· trong đó {data.duplicate_primary.toLocaleString('vi-VN')} bản gốc của nhóm trùng vẫn “Đầy đủ”</Typography.Text>}</Space>
    <ReviewReasonSummary data={data} />
    {!isDocument && noValid > 0 && <Alert type="warning" showIcon title={`${noValid}/${data.fields.length} trường chuẩn không có giá trị hợp lệ nào trong toàn batch`} description="Thường do mapping policy đang áp dụng không khớp tên trường của collection này (trường nguồn không tồn tại → MISSING) hoặc giá trị nguồn không đúng định dạng/tập giá trị mà policy yêu cầu (→ INVALID). Đối chiếu cột “Trường nguồn” với dữ liệu MongoDB thực tế." />}
    <Table rowKey="canonical_path" size="small" pagination={false} columns={columns} dataSource={data.fields} scroll={{x: 1100}} />
  </Space>;
}

function ObservationPanel({runId, assetId}: {runId: string; assetId: string}) {
  const query = useQuery({queryKey: ['layer2', 'm04-output', runId, assetId, 'observations'], queryFn: () => getM04Observations(runId, assetId)});
  if (query.error) return <Alert type="error" showIcon title="Không tải được observations" description={(query.error as Error).message} />;
  return <Space orientation="vertical" style={{width: '100%'}}>
    <Typography.Paragraph type="secondary">Observation là cảnh báo chất lượng M04 ghi lại khi chuẩn hóa (ví dụ giá trị sai định dạng, trường lạ, nghi trùng). Hiển thị tối đa 200 observation đầu tiên của asset này trong run.</Typography.Paragraph>
    <Table rowKey="observation_id" size="small" loading={query.isLoading} dataSource={query.data?.items ?? []} scroll={{x: 900}} locale={{emptyText: <Empty description="Không có observation" />}} columns={[
      {title: 'Mã', dataIndex: 'code'},
      {title: 'Mức độ', dataIndex: 'severity', render: value => <Tag color={value === 'ERROR' ? 'error' : value === 'WARNING' ? 'gold' : 'default'}>{String(value)}</Tag>},
      {title: 'Trường nguồn', dataIndex: 'source_path'},
      {title: 'Số bản ghi ảnh hưởng', dataIndex: 'affected_count'},
      {title: 'Cần review', dataIndex: 'review_required', render: value => value ? <Tag color="gold">Có</Tag> : <Tag>Không</Tag>},
    ]} />
  </Space>;
}

function DocumentTableBlock({table, elements}: {table: M04Element; elements: M04Element[]}) {
  const rowIds = new Set(elements.filter(item => item.element_kind === 'TABLE_ROW' && item.parent_element_id === table.document_element_id).map(item => item.document_element_id));
  const cells = elements.filter(item => item.element_kind === 'CELL' && (item.parent_element_id === table.document_element_id || (item.parent_element_id !== null && rowIds.has(item.parent_element_id))));
  const rows = Math.max(0, ...cells.map(cell => (cell.table_row ?? 0) + 1));
  const cols = Math.max(0, ...cells.map(cell => (cell.table_column ?? 0) + 1));
  const grid: string[][] = Array.from({length: rows}, () => Array.from({length: cols}, () => ''));
  for (const cell of cells) grid[cell.table_row ?? 0]![cell.table_column ?? 0] = cell.text;
  return <div className="m04-doc-block"><span className="m04-order">#{table.reading_order} TABLE</span>
    {rows ? <table className="m04-doc-table"><tbody>{grid.map((row, rowIndex) => <tr key={rowIndex}>{row.map((value, colIndex) => <td key={colIndex}>{value}</td>)}</tr>)}</tbody></table> : <Typography.Text type="secondary">{table.text || 'Bảng không có ô'}</Typography.Text>}
  </div>;
}

function DocumentView({output}: {output: M04Output}) {
  const elements = output.elements ?? [];
  const blocks: ReactNode[] = [];
  for (const element of elements) {
    if (element.element_kind === 'CELL' || element.element_kind === 'TABLE_ROW') continue;
    if (element.element_kind === 'TABLE') {
      blocks.push(<DocumentTableBlock key={element.document_element_id} table={element} elements={elements} />);
    } else if (element.element_kind === 'HEADING') {
      blocks.push(<div key={element.document_element_id} className="m04-doc-block"><span className="m04-order">#{element.reading_order} HEADING</span><Typography.Title level={4}>{element.text}</Typography.Title></div>);
    } else {
      blocks.push(<div key={element.document_element_id} className="m04-doc-block"><span className="m04-order">#{element.reading_order} {element.element_kind}</span><Typography.Paragraph>{element.text || <Typography.Text type="secondary">(không có văn bản hợp lệ)</Typography.Text>}</Typography.Paragraph></div>);
    }
  }
  return <div className="m04-document">{blocks.length ? blocks : <Empty description="Tài liệu không có element" />}</div>;
}

function ElementTable({output}: {output: M04Output}) {
  return <Table rowKey="document_element_id" size="small" dataSource={output.elements ?? []} scroll={{x: 900}} pagination={{pageSize: 50}} columns={[
    {title: 'Thứ tự đọc', dataIndex: 'reading_order', width: 100},
    {title: 'Loại', dataIndex: 'element_kind', width: 120, render: value => <Tag>{String(value)}</Tag>},
    {title: 'Văn bản chuẩn hóa', dataIndex: 'text'},
    {title: 'Trạng thái trường', render: (_, row: M04Element) => <Space wrap>{row.fields.map(field => <FieldStateTag key={field.field_id} state={field.state} />)}</Space>},
    {title: 'Dòng/Cột', render: (_, row: M04Element) => row.table_row == null ? '—' : `${row.table_row}/${row.table_column}`},
    {title: 'Citation locator', dataIndex: 'citation_locator_id', render: value => <ShortId value={String(value)} label="citation locator" />},
  ]} />;
}

function M04BatchViewer({runId, artifactId}: {runId: string; artifactId: string}) {
  const [pageSize, setPageSize] = useState(25);
  const [cursors, setCursors] = useState<(string | null)[]>([null]);
  const [selected, setSelected] = useState<M04Output>();
  const [jsonIndex, setJsonIndex] = useState(0);
  const [activeTab, setActiveTab] = useState<string>();
  const includeSource = activeTab === 'compare';
  const cursor = cursors[cursors.length - 1] ?? null;
  const query = useQuery({
    queryKey: ['layer2', 'm04-output', runId, artifactId, cursor, pageSize, includeSource],
    queryFn: () => getM04OutputPage(runId, artifactId, cursor, pageSize, includeSource),
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  });
  if (query.error) return <Alert type="error" showIcon title="Không đọc được output M04" description={(query.error as Error).message} />;
  const page = query.data;
  if (!page) return <Card loading title="Đang đọc output M04…" />;
  const isDocument = page.output_kind === 'NORMALIZED_ARTIFACT';
  const first = page.items[0];
  const resetPaging = (size: number) => {setPageSize(size); setCursors([null]); setJsonIndex(0);};
  const pager = <Space wrap>
    <Button icon={<LeftOutlined />} disabled={cursors.length <= 1 || query.isFetching} onClick={() => {setCursors(cursors.slice(0, -1)); setJsonIndex(0);}}>Trang trước</Button>
    <Button icon={<RightOutlined />} iconPosition="end" disabled={!page.next_cursor || query.isFetching} onClick={() => {setCursors([...cursors, page.next_cursor ?? null]); setJsonIndex(0);}}>Trang sau</Button>
    <Typography.Text>Đang xem output <strong>{page.items.length ? page.position_start + 1 : 0}–{page.position_start + page.items.length}</strong> / {page.output_count.toLocaleString('vi-VN')}</Typography.Text>
    {!isDocument && <Select value={pageSize} onChange={resetPaging} aria-label="Số output mỗi trang" options={[10, 25, 50, 100].map(value => ({value, label: `${value} / trang`}))} />}
  </Space>;
  const jsonTab = <Space orientation="vertical" style={{width: '100%'}}>
    <Typography.Paragraph type="secondary">JSON đúng như M04 công bố cho module phía sau (M05–M08) qua public contract NormalizationBatchPageV1.</Typography.Paragraph>
    {page.items.length > 1 && <Select style={{minWidth: 220}} value={jsonIndex} onChange={setJsonIndex} aria-label="Chọn output" options={page.items.map((item, index) => ({value: index, label: `Output #${item.position + 1}`}))} />}
    {page.items[jsonIndex] && <JsonBlock value={page.items[jsonIndex].raw} />}
  </Space>;
  const recordTabs = [
    {key: 'table', label: 'Bảng dữ liệu chuẩn hóa', children: <Space orientation="vertical" style={{width: '100%'}}>{pager}<RecordTable page={page} onOpen={setSelected} /></Space>},
    {key: 'schema', label: 'Định dạng chuẩn (schema)', children: <PageSchema items={page.items} />},
  ];
  const documentTabs = [
    {key: 'document', label: 'Nội dung tài liệu', children: <Space orientation="vertical" style={{width: '100%'}}>{page.output_count > 1 && pager}{page.items.map(item => <DocumentView key={item.output_id} output={item} />)}</Space>},
    {key: 'elements', label: 'Danh sách element', children: <Space orientation="vertical" style={{width: '100%'}}>{page.items.map(item => <ElementTable key={item.output_id} output={item} />)}</Space>},
    {key: 'schema', label: 'Định dạng chuẩn (schema)', children: <PageSchema items={page.items} />},
  ];
  return <Card title={<Space>{isDocument ? <FileTextOutlined /> : <DatabaseOutlined />}<span>{page.asset_display_name}</span><Tag color={isDocument ? 'geekblue' : 'green'}>{outputKindLabel[page.output_kind] ?? page.output_kind}</Tag></Space>} extra={<Button icon={<ReloadOutlined />} loading={query.isFetching} onClick={() => void query.refetch()}>Tải lại</Button>}>
    <Space orientation="vertical" size="large" style={{width: '100%'}}>
      <Descriptions column={{xs: 1, md: 2, xl: 3}} bordered size="small" items={[
        {key: 'source', label: 'Nguồn', children: page.source_display_name ?? '—'},
        {key: 'kind', label: 'Loại asset', children: dataKindLabel(page.data_kind)},
        {key: 'count', label: 'Tổng số output', children: page.output_count.toLocaleString('vi-VN')},
        {key: 'policy', label: 'Normalization policy', children: first?.normalization_policy ?? '—'},
        {key: 'mapping', label: 'Mapping policy', children: first?.mapping_policy ?? '—'},
        {key: 'input', label: 'Input từ', children: first ? (first.input_kind === 'DOCUMENT_EXTRACTION_BATCH' ? 'M03 · nội dung tài liệu đã trích xuất' : 'M02 · bản ghi MongoDB thô') : '—'},
        {key: 'batch', label: 'Batch ID', children: <ShortId value={page.batch_id} label="batch ID" />},
        {key: 'root', label: 'Root checksum', children: <ShortId value={page.root_checksum} label="root checksum" />},
        {key: 'step', label: 'Step run', children: <ShortId value={page.step_run_id} label="step run ID" />},
      ]} />
      <Tabs activeKey={activeTab} onChange={setActiveTab} items={[
        ...(isDocument ? documentTabs : recordTabs),
        {key: 'compare', label: 'So sánh trước / sau M04', children: <Space orientation="vertical" style={{width: '100%'}}>
          {page.source_error && <Alert type="error" showIcon title="Không đọc được dữ liệu gốc" description={page.source_error} />}
          {!page.source_included && !page.source_error && query.isFetching && <Card loading title="Đang đọc dữ liệu gốc từ M02/M03…" />}
          {page.source_included && (isDocument
            ? page.items.map(item => <DocumentCompare key={item.output_id} output={item} />)
            : <Space orientation="vertical" style={{width: '100%'}}>{pager}<RecordCompare page={page} /></Space>)}
        </Space>},
        {key: 'summary', label: 'Thống kê toàn batch', children: <BatchSummaryPanel runId={runId} artifactId={artifactId} isDocument={isDocument} />},
        {key: 'observations', label: 'Observations', children: <ObservationPanel runId={runId} assetId={page.asset_id} />},
        {key: 'json', label: 'JSON output chuẩn', children: jsonTab},
      ]} />
    </Space>
    <RecordDrawer output={selected} onClose={() => setSelected(undefined)} />
  </Card>;
}

export function Layer2M04OutputPage() {
  const [params, setParams] = useSearchParams();
  const runs = useQuery({queryKey: ['layer2', 'runs'], queryFn: getLayer2Runs});
  const sortedRuns = useMemo(() => [...(runs.data?.items ?? [])].sort((a, b) => String(b.started_at ?? '').localeCompare(String(a.started_at ?? ''))), [runs.data]);
  const runId = params.get('run') ?? sortedRuns.find(run => run.normalized_outputs > 0)?.run_id ?? null;
  const artifactId = params.get('artifact');
  const outputs = useQuery({queryKey: ['layer2', 'runs', runId, 'outputs', 'L2-M04'], queryFn: () => getLayer2RunOutputsByModule(runId ?? '', 'L2-M04'), enabled: !!runId});
  const assets = useQuery({queryKey: ['layer2', 'runs', runId, 'assets'], queryFn: () => getLayer2RunAssets(runId ?? ''), enabled: !!runId});
  const assetById = useMemo(() => new Map((assets.data?.items ?? []).map(asset => [asset.asset_id, asset] as const)), [assets.data]);
  const select = (nextRun: string, nextArtifact?: string) => setParams(nextArtifact ? {run: nextRun, artifact: nextArtifact} : {run: nextRun});
  const runOptions = useMemo(() => {
    const groups = new Map<string, {label: string; value: string}[]>();
    for (const run of sortedRuns) {
      const source = run.source_display_name ?? run.source_id ?? 'Nguồn không rõ';
      const label = `${formatDate(run.started_at)} · ${run.asset_count} asset · ${run.normalized_outputs} batch M04 · ${run.state}${run.is_latest_attempt ? '' : ' (lịch sử)'}`;
      groups.set(source, [...(groups.get(source) ?? []), {label, value: run.run_id}]);
    }
    return [...groups.entries()].map(([label, options]) => ({label, options}));
  }, [sortedRuns]);
  const selectedRun = sortedRuns.find(run => run.run_id === runId);
  const columns: ColumnsType<Layer2Artifact> = [
    {title: 'Asset', dataIndex: 'asset_display_name', render: value => <strong>{String(value)}</strong>},
    {title: 'Loại', render: (_, row) => {const asset: Layer2Asset | undefined = assetById.get(row.asset_id); return asset ? <Tag color={asset.data_kind === 'MONGODB_DOCUMENTS' ? 'green' : 'geekblue'}>{dataKindLabel(asset.data_kind)}{asset.mime_type ? ` · ${asset.mime_type}` : ''}</Tag> : '—';}},
    {title: 'Số output', dataIndex: 'item_count', render: value => value == null ? '—' : Number(value).toLocaleString('vi-VN')},
    {title: 'Artifact ID', dataIndex: 'artifact_id', render: value => <ShortId value={String(value)} label="artifact ID" />},
    {title: 'Checksum', dataIndex: 'checksum_sha256', render: value => <ShortId value={String(value)} label="checksum" />},
    {title: 'Thao tác', render: (_, row) => <Button type={row.artifact_id === artifactId ? 'primary' : 'default'} onClick={() => select(row.run_id, row.artifact_id)}>Xem dữ liệu</Button>},
  ];
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div><Typography.Text className="eyebrow">LAYER 2 · M04 OUTPUT</Typography.Text><Typography.Title level={1}>Dữ liệu sau chuẩn hóa</Typography.Title><Typography.Paragraph>Xem trực tiếp output mà M04 đã niêm phong cho từng collection MongoDB và từng tài liệu: giá trị đã chuẩn hóa, trạng thái từng trường, định dạng chuẩn và JSON đúng như module phía sau nhận được.</Typography.Paragraph></div></div>
    {runs.error && <Alert type="error" showIcon title="Không tải được danh sách run" description={(runs.error as Error).message} />}
    <Card title="1. Chọn lần chạy (run)">
      <Space orientation="vertical" style={{width: '100%'}}>
        <Select showSearch={{optionFilterProp: 'label'}} loading={runs.isLoading} style={{width: '100%'}} placeholder="Chọn run Layer 2" value={runId ?? undefined} onChange={value => select(value)} options={runOptions} aria-label="Chọn run Layer 2" />
        {selectedRun && <Space wrap><StatusTag state={selectedRun.state} cancellationContext={selectedRun.cancellation_context} /><Typography.Text type="secondary">Run</Typography.Text><ShortId value={selectedRun.run_id} label="run ID" /></Space>}
      </Space>
    </Card>
    {runId && <Card title="2. Chọn batch M04 (mỗi collection / tài liệu là một batch)">
      {outputs.error ? <Alert type="error" showIcon title="Không tải được output M04" description={(outputs.error as Error).message} /> :
        <Table rowKey="artifact_id" size="small" loading={outputs.isLoading} columns={columns} dataSource={outputs.data?.items ?? []} scroll={{x: 900}} pagination={{pageSize: 10, showSizeChanger: false}} onRow={row => ({onDoubleClick: () => select(row.run_id, row.artifact_id)})} locale={{emptyText: <Empty description="Run này chưa có output M04 nào được niêm phong" />}} />}
    </Card>}
    {runId && artifactId ? <M04BatchViewer key={`${runId}:${artifactId}`} runId={runId} artifactId={artifactId} /> : runId && <Alert type="info" showIcon title="Bấm “Xem dữ liệu” ở một batch để xem output M04 của collection/tài liệu đó." />}
  </div>;
}
