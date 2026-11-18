import type {DocumentProfile, EntityProfile, M06ArtifactItem, ProfileDocument} from '../../../api/management';
import {codeLabel, documentTypeLabel, entityTypeLabel, topicLabel} from './shared';

/**
 * "Kết luận tổng": a few business sentences assembled from M06 artifacts that
 * are already ACCEPTED (rule facts, or rule + model agreement).  Model-only
 * findings never enter a conclusion; they are only counted as "chờ duyệt".
 * Nothing here calls a model or invents a fact.
 */
export type Insight = {
  status: 'ATTENTION' | 'NORMAL';
  headline: string;
  points: string[];
  pending: number;
};

/** Accepted claims that mean "this case still needs someone". */
const ATTENTION_CLAIMS: Record<string, {polarity: string; text: string}> = {
  CASE_CLOSABLE: {polarity: 'NEGATIVE', text: 'chưa đủ cơ sở để đóng hồ sơ'},
  SOURCES_CONSISTENT: {polarity: 'NEGATIVE', text: 'các nguồn dữ liệu chưa thống nhất, cần kiểm tra'},
  REQUIRES_AUTHORIZED_APPROVAL: {polarity: 'POSITIVE', text: 'đang chờ người có thẩm quyền xác nhận'},
  CONCLUSION_PROVISIONAL: {polarity: 'POSITIVE', text: 'kết luận mới là tạm thời'},
  UNTRUSTED_INSTRUCTION_IN_CONTENT: {polarity: 'POSITIVE', text: 'có yêu cầu đòi bỏ qua quy trình (cần cảnh giác)'},
};

const accepted = (item: M06ArtifactItem | null | undefined): item is M06ArtifactItem => item?.disposition === 'ACCEPTED';

function scalar(item: M06ArtifactItem): string | undefined {
  if (item.value && typeof item.value === 'object') {
    const inner = (item.value as {value?: unknown}).value;
    return inner === undefined || inner === null ? undefined : String(inner);
  }
  return item.value === null || item.value === undefined ? undefined : String(item.value);
}

function countOf(facts: M06ArtifactItem[], key: string): number | undefined {
  const fact = facts.find(item => item.semantic_key === key && accepted(item));
  const value = fact ? Number(scalar(fact)) : Number.NaN;
  return Number.isFinite(value) ? value : undefined;
}

export type CaseFinding = {asset_id: string; name: string; topics: string[]; issues: string[]; type: string | null; pending: number};

/** What one document establishes about its case. */
export function caseFinding(document: ProfileDocument): CaseFinding {
  const topics = document.topics.filter(accepted).map(item => codeLabel(topicLabel, scalar(item)));
  const issues = document.claims.filter(accepted).flatMap(item => {
    const rule = ATTENTION_CLAIMS[item.details.predicate ?? ''];
    return rule && rule.polarity === item.details.polarity ? [rule.text] : [];
  });
  const all = [document.document_type, ...document.topics, ...document.claims, document.summary];
  return {
    asset_id: document.asset_id,
    name: document.document_name,
    topics,
    issues: [...new Set(issues)],
    type: accepted(document.document_type) ? codeLabel(documentTypeLabel, scalar(document.document_type)) : null,
    pending: all.filter(item => item && item.disposition === 'REVIEW_REQUIRED').length,
  };
}

function caseSentence(finding: CaseFinding): string {
  const about = finding.topics.length ? finding.topics.join(', ') : 'chưa xác định chủ đề';
  return finding.issues.length
    ? `Vụ việc “${about}” (${finding.name}) đang mở: ${finding.issues.join('; ')}.`
    : `Vụ việc “${about}” (${finding.name}): không có vấn đề nào được ghi nhận.`;
}

function slaPoint(facts: M06ArtifactItem[]): {text: string | null; breached: number} {
  const sla = facts.filter(item => item.semantic_key === 'ticket.first_response_sla' && accepted(item));
  if (!sla.length) return {text: null, breached: 0};
  const breached = sla.filter(item => item.details.conclusion_code === 'BREACHED').length;
  const within = sla.filter(item => item.details.conclusion_code === 'WITHIN_SLA').length;
  const text = breached
    ? `Phản hồi khiếu nại: ${breached} ticket TRỄ HẠN, ${within} ticket đúng hạn.`
    : `Phản hồi khiếu nại: ${within === 1 ? 'ticket được' : `cả ${within} ticket đều được`} trả lời đúng hạn.`;
  return {text, breached};
}

export function entityInsight(profile: EntityProfile): Insight {
  const {entity} = profile;
  const kind = codeLabel(entityTypeLabel, entity.entity_type);
  const relatedFacts = profile.related.flatMap(item => item.facts);
  const points: string[] = [];
  if (entity.entity_type === 'CUSTOMER') {
    const orders = countOf(profile.facts, 'customer.order_count') ?? profile.related.filter(item => item.relation_type === 'PLACED').length;
    const tickets = countOf(profile.facts, 'customer.ticket_count') ?? profile.related.filter(item => item.relation_type === 'RAISED_BY').length;
    points.push(`Đã đặt ${orders} đơn hàng, gửi ${tickets} ticket khiếu nại, được nhắc trong ${profile.documents.length} tài liệu nghiệp vụ.`);
  } else {
    const owner = profile.related.find(item => item.entity.entity_type === 'CUSTOMER');
    const others = profile.related.filter(item => item.entity.entity_type !== 'CUSTOMER').map(item => `${codeLabel(entityTypeLabel, item.entity.entity_type).toLowerCase()} ${item.entity.title}`);
    points.push(`${kind} của khách ${owner ? owner.entity.title : '(chưa xác định)'}${others.length ? `, liên quan ${others.join(', ')}` : ''}; được nhắc trong ${profile.documents.length} tài liệu.`);
  }
  const sla = slaPoint([...profile.facts, ...relatedFacts]);
  if (sla.text) points.push(sla.text);
  const findings = profile.documents.map(caseFinding);
  const open = findings.filter(item => item.issues.length);
  findings.forEach(item => points.push(caseSentence(item)));
  const pending = findings.reduce((total, item) => total + item.pending, 0);
  const attention = open.length > 0 || sla.breached > 0;
  const headline = attention
    ? `${kind} ${entity.title}: cần chú ý — ${[
      open.length ? `${open.length} vụ việc đang mở (${open.flatMap(item => item.topics).join(', ') || 'chưa rõ chủ đề'})` : '',
      sla.breached ? `${sla.breached} ticket trễ hạn` : '',
    ].filter(Boolean).join(', ')}.`
    : `${kind} ${entity.title}: không có vấn đề nào cần xử lý.`;
  return {status: attention ? 'ATTENTION' : 'NORMAL', headline, points, pending};
}

export function documentInsight(profile: DocumentProfile): Insight {
  const finding = caseFinding(profile.document);
  const linked = [...new Set(profile.mentions.flatMap(item => (item.linked ?? []).map(entity => `${codeLabel(entityTypeLabel, entity.entity_type).toLowerCase()} ${entity.title}`)))];
  const points = [
    `${finding.type ?? 'Tài liệu'} về: ${finding.topics.length ? finding.topics.join(', ') : 'chưa xác định chủ đề'}.`,
    linked.length ? `Liên quan tới ${linked.join(', ')}.` : 'Chưa nối được tới khách hàng/đơn/ticket nào.',
    finding.issues.length ? `Tình trạng: ${finding.issues.join('; ')}.` : 'Tình trạng: không có vấn đề nào được ghi nhận.',
  ];
  return {
    status: finding.issues.length ? 'ATTENTION' : 'NORMAL',
    headline: finding.issues.length ? `${finding.name}: vụ việc đang mở, cần kiểm tra.` : `${finding.name}: không có vấn đề nào cần xử lý.`,
    points,
    pending: finding.pending,
  };
}
