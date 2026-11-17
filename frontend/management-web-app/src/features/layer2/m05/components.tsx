import {CheckOutlined, CloseOutlined} from '@ant-design/icons';
import {useMutation, useQueryClient} from '@tanstack/react-query';
import {Alert, App, Button, Card, Input, Modal, Progress, Space, Tag, Tooltip, Typography} from 'antd';
import {Fragment, useState} from 'react';
import {Link} from 'react-router-dom';
import {decideEntityReview, type EntityCard, type ExplorerMember, type ExplorerReview, type ExplorerStatus, type MatchedValue, type ReviewStatus} from '../../../api/management';
import {entityTypeMeta, fieldLabels, fieldStateLabel, formatValue, keyFields, mentionTypeLabel, reasonLabel, roleLabel} from './labels';

export const numberFormat = new Intl.NumberFormat('vi-VN');
export const fmt = (value: number | null | undefined) => (value === null || value === undefined ? '—' : numberFormat.format(value));

export function BuildingNotice({status}: {status: ExplorerStatus}) {
  if (status.state === 'ERROR') {
    return <Alert type="error" showIcon title="Không nạp được kết quả M05" description={status.error ?? 'Lỗi không xác định'} />;
  }
  const percent = status.total ? Math.round(status.done * 100 / status.total) : 0;
  return <Card>
    <Space orientation="vertical" style={{width: '100%'}}>
      <Typography.Text strong>Đang tổng hợp kết quả Entity Resolution…</Typography.Text>
      <Typography.Text type="secondary">
        Hệ thống đang ghép thực thể, hồ sơ nguồn, bản ghi M04, văn bản PDF và quan hệ thành một chỉ mục để xem nhanh (lần đầu mất khoảng 1–2 phút).
      </Typography.Text>
      <Progress percent={percent} status="active" format={() => `${status.done}/${status.total}`} />
      <Typography.Text type="secondary">Bước hiện tại: {status.stage || 'Khởi động'} · {status.elapsed_seconds} giây</Typography.Text>
    </Space>
  </Card>;
}

export function EntityTypeTag({type}: {type: string}) {
  const meta = entityTypeMeta[type];
  return <Tag color={meta?.color}>{meta?.label ?? type}</Tag>;
}

export function EntityLink({card, strong = true}: {card: EntityCard; strong?: boolean}) {
  return <Link to={`/layer2/entities/${encodeURIComponent(card.entity_id)}`}>
    <Typography.Text strong={strong}>{card.title}</Typography.Text>
  </Link>;
}

/** Text with every occurrence of ``needle`` highlighted. */
export function Highlighted({text, needle}: {text: string; needle: string | null | undefined}) {
  if (!needle || !text.includes(needle)) return <>{text}</>;
  const parts = text.split(needle);
  return <>{parts.map((part, index) => <Fragment key={index}>{part}{index < parts.length - 1 && <mark className="m05-mark">{needle}</mark>}</Fragment>)}</>;
}

export function MatchedChips({matched}: {matched: MatchedValue[]}) {
  if (!matched.length) return <Typography.Text type="secondary">Không có giá trị trùng</Typography.Text>;
  return <Space wrap size={4}>{matched.map(item => <Tag key={`${item.left_role}-${item.value}`} color="gold">{roleLabel(item.left_role)}: {item.value}</Tag>)}</Space>;
}

/** One source record (M04 record or PDF line) that became a member. */
export function MemberCard({member, index, highlight = new Set<string>(), title}: {member: ExplorerMember; index?: number; highlight?: Set<string>; title?: string}) {
  const heading = title ?? (index !== undefined ? `Hồ sơ #${index + 1}` : 'Hồ sơ nguồn');
  if (member.mention) {
    const mention = member.mention;
    return <Card size="small" className="m05-member" title={<Space wrap><span>{heading}</span><Tag color="purple">PDF</Tag></Space>}>
      <Space orientation="vertical" size={4} style={{width: '100%'}}>
        <Typography.Text type="secondary">{member.source_display_name} · {mention.document_name}{mention.reading_order ? ` · dòng ${mention.reading_order}` : ''}</Typography.Text>
        <Typography.Text>{mentionTypeLabel[mention.mention_type ?? ''] ?? mention.mention_type}: <Typography.Text strong>{mention.value}</Typography.Text></Typography.Text>
        {mention.text && <blockquote className="m05-quote"><Highlighted text={mention.text} needle={mention.value} /></blockquote>}
      </Space>
    </Card>;
  }
  const fields = member.record?.fields ?? {};
  const preferred = keyFields[member.entity_type] ?? [];
  const rows = preferred.filter(path => path in fields);
  return <Card size="small" className="m05-member" title={<Space wrap><span>{heading}</span><Tag color="cyan">MongoDB</Tag></Space>}>
    <Typography.Text type="secondary">{member.source_display_name} · {member.asset_display_name}</Typography.Text>
    {rows.length ? <dl className="m05-fields">
      {rows.map(path => {
        const field = fields[path]!;
        const text = formatValue(field.value);
        const matched = field.state === 'VALID' && highlight.has(text);
        return <Fragment key={path}>
          <dt>{fieldLabels[path] ?? path}</dt>
          <dd className={matched ? 'm05-matched' : undefined}>
            {field.state === 'VALID' ? text : <Tooltip title="Trạng thái trường sau chuẩn hóa M04"><Tag>{fieldStateLabel[field.state] ?? field.state}</Tag></Tooltip>}
          </dd>
        </Fragment>;
      })}
    </dl> : <dl className="m05-fields">
      {Object.entries(member.values).map(([role, value]) => <Fragment key={role}><dt>{roleLabel(role, member.entity_type)}</dt><dd className={highlight.has(value) ? 'm05-matched' : undefined}>{value}</dd></Fragment>)}
    </dl>}
  </Card>;
}

export const reviewStatusMeta: Record<ReviewStatus, {label: string; color: string}> = {
  PENDING: {label: 'Cần người duyệt', color: 'orange'},
  APPROVED: {label: 'Đã duyệt · đã nối', color: 'green'},
  REJECTED: {label: 'Đã từ chối · không nối', color: 'red'},
  MIXED: {label: 'Quyết định không đồng nhất', color: 'gold'},
};

const relationAction: Record<string, string> = {
  PLACED: 'nối đơn hàng này với khách hàng',
  RAISED_BY: 'nối ticket này với khách hàng',
  MENTIONS: 'nối mention trong PDF với thực thể',
  CONCERNS_ORDER: 'nối ticket với đơn hàng',
};

/** Approve / reject one review group; the decision is durable and immutable. */
export function ReviewActions({review}: {review: ExplorerReview}) {
  const {message} = App.useApp();
  const cache = useQueryClient();
  const [action, setAction] = useState<'APPROVE' | 'REJECT' | null>(null);
  const [note, setNote] = useState('');
  const decide = useMutation({
    mutationFn: (selected: 'APPROVE' | 'REJECT') => decideEntityReview(review.review_requirement_id, selected, note),
    onSuccess: result => {
      setAction(null);
      setNote('');
      void message.success(result.action === 'APPROVE'
        ? `Đã duyệt ${result.requirements} yêu cầu, tạo ${result.relations_created} quan hệ`
        : `Đã từ chối ${result.requirements} yêu cầu`);
      void cache.invalidateQueries({queryKey: ['layer2', 'm05-explorer']});
    },
  });
  const status = review.status ?? 'PENDING';
  if (status !== 'PENDING') {
    const decision = review.decision;
    return <Typography.Text type="secondary">
      {decision?.action === 'APPROVE' ? 'Duyệt' : 'Từ chối'} bởi {decision?.actor_id ?? '—'}
      {decision?.decided_at ? ` lúc ${new Date(decision.decided_at).toLocaleString('vi-VN')}` : ''}
      {decision?.note ? ` · “${decision.note}”` : ''}
    </Typography.Text>;
  }
  const target = relationAction[review.relation_type ?? ''] ?? 'liên kết hai bên';
  return <>
    <Space wrap>
      <Button type="primary" icon={<CheckOutlined />} onClick={() => setAction('APPROVE')}>Duyệt – {target}</Button>
      <Button danger icon={<CloseOutlined />} onClick={() => setAction('REJECT')}>Từ chối</Button>
    </Space>
    <Modal
      open={action !== null}
      title={action === 'APPROVE' ? 'Xác nhận duyệt liên kết' : 'Xác nhận từ chối liên kết'}
      okText={action === 'APPROVE' ? 'Duyệt' : 'Từ chối'}
      okButtonProps={{danger: action === 'REJECT', loading: decide.isPending}}
      cancelText="Hủy"
      onCancel={() => { setAction(null); decide.reset(); }}
      onOk={() => action && decide.mutate(action)}
    >
      <Space orientation="vertical" style={{width: '100%'}}>
        <Typography.Paragraph>
          {action === 'APPROVE'
            ? `M05 sẽ ${target} (${review.requirement_count ?? 1} yêu cầu gốc). Quyết định được lưu vĩnh viễn và áp dụng cho các lần chạy M05 sau.`
            : 'M05 ghi nhận hai bên KHÔNG liên quan. Quyết định được lưu vĩnh viễn; cặp này sẽ không bị đưa ra duyệt lại.'}
        </Typography.Paragraph>
        <Input.TextArea aria-label="Ghi chú quyết định" placeholder="Ghi chú (không bắt buộc), ví dụ: đã gọi xác minh với khách" maxLength={500} value={note} onChange={event => setNote(event.target.value)} />
        {decide.error && <Alert type="error" showIcon title="Không lưu được quyết định" description={(decide.error as Error).message} />}
      </Space>
    </Modal>
  </>;
}

export function ReviewPair({review}: {review: ExplorerReview}) {
  const matched = new Set(review.matched.map(item => item.value));
  const status = reviewStatusMeta[review.status ?? 'PENDING'];
  return <Card size="small" className="m05-review">
    <Space orientation="vertical" style={{width: '100%'}} size="small">
      <Space wrap>
        <Tag color={status.color}>{status.label}</Tag>
        {review.reason_codes.map(code => <Typography.Text key={code} type="secondary">{reasonLabel(code)}</Typography.Text>)}
        {(review.requirement_count ?? 1) > 1 && <Tag>{review.requirement_count} hồ sơ của khách hàng cùng khớp</Tag>}
      </Space>
      <div className="m05-review-grid">
        {review.sides.map((side, index) => <div key={side.member.member_id}>
          {side.entity && <Space wrap style={{marginBottom: 6}}><EntityTypeTag type={side.entity.entity_type} /><EntityLink card={side.entity} /></Space>}
          <MemberCard member={side.member} highlight={matched} title={index === 0 ? 'Bên A' : 'Bên B'} />
        </div>)}
      </div>
      <Space wrap><Typography.Text strong>Giá trị trùng:</Typography.Text><MatchedChips matched={review.matched} /></Space>
      <ReviewActions review={review} />
    </Space>
  </Card>;
}
