import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';
import type {StatusVariant} from '../../../shared/status/statusMap';
import {assetSchema} from '../detail/detailModel';

export {formatStamp, ELIGIBILITY, ELIGIBILITY_VARIANT, relativeTime} from '../detail/detailModel';

export const candidateSummarySchema = z.looseObject({
  candidate_id: z.string(),
  source_id: z.string(),
  state: z.string(),
  change_type: z.string().optional(),
  created_at: z.string().optional(),
  decision_version: z.number().default(0),
  expected_manifest_version: z.number().default(0),
  publication_gate: z.string().optional(),
  publication_blockers: z.array(z.string()).default([]),
  allowed_actions: z.array(z.string()).default([]),
});
export type CandidateSummary = z.infer<typeof candidateSummarySchema>;
export const candidatePageSchema = z.looseObject({items: z.array(candidateSummarySchema)});

export const reviewedAssetSchema = assetSchema.extend({
  review: z.looseObject({actor: z.string().optional(), timestamp: z.string().optional()}).optional(),
});
export type CandidateAsset = z.infer<typeof reviewedAssetSchema>;

export const candidateDetailSchema = candidateSummarySchema.extend({
  checksum: z.string().optional(),
  policy_version: z.string().optional(),
  assets: z.array(reviewedAssetSchema).default([]),
});
export type CandidateDetail = z.infer<typeof candidateDetailSchema>;

export const receiptSchema = z.looseObject({
  receipt_id: z.string().optional(),
  candidate_id: z.string().optional(),
  manifest_id: z.string(),
  manifest_version: z.number(),
  published_at: z.string(),
  replayed: z.boolean().optional(),
  handoff: z.looseObject({delivery_state: z.string().optional(), integrity_checksum: z.string().optional()}).optional(),
});
export type PublishReceipt = z.infer<typeof receiptSchema>;

export const manifestRowsSchema = z.looseObject({
  items: z.array(z.looseObject({manifest_id: z.string(), manifest_version: z.number(), candidate_id: z.string().optional(), published_at: z.string(), checksum: z.string().optional(), handoff_state: z.string().optional(), status: z.string().optional()})),
});

const scopeOf = (session: SessionIdentity) => [session.organizationId, session.roles.join(',')] as const;

export const approvalQueries = {
  list: (session: SessionIdentity) => ({
    queryKey: ['candidates', 'list', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.candidates, {schema: candidatePageSchema, query: {page_size: 200}, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
  detail: (session: SessionIdentity, candidateId: string) => ({
    queryKey: ['candidates', 'detail', candidateId, ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.candidate(candidateId), {schema: candidateDetailSchema, signal}),
    refetchInterval: POLL.static,
    ...POLLING_DEFAULTS,
  }),
  manifests: (session: SessionIdentity, sourceId: string) => ({
    queryKey: ['manifests', sourceId, 'approvals', ...scopeOf(session)],
    queryFn: ({signal}: {signal: AbortSignal}) => apiGet(routes.sourceManifests(sourceId), {schema: manifestRowsSchema, signal}),
    refetchInterval: false as const,
  }),
};

export const GROUPS = [
  {key: 'pending', label: 'Chờ duyệt', states: ['READY', 'PENDING_APPROVAL']},
  {key: 'approved', label: 'Đã duyệt chưa publish', states: ['APPROVED']},
  {key: 'published', label: 'Đã publish', states: ['PUBLISHED']},
  {key: 'rejected', label: 'Từ chối', states: ['REJECTED', 'NEEDS_CHANGES', 'EXPIRED', 'SUPERSEDED']},
] as const;
export type GroupKey = (typeof GROUPS)[number]['key'];

export const groupOf = (state: string): GroupKey => GROUPS.find(group => (group.states as readonly string[]).includes(state))?.key ?? 'rejected';

export const STATE_LABEL: Record<string, string> = {
  READY: 'Sẵn sàng duyệt', PENDING_APPROVAL: 'Chờ duyệt', APPROVED: 'Đã duyệt', PUBLISHED: 'Đã publish', REJECTED: 'Từ chối', NEEDS_CHANGES: 'Cần chỉnh sửa', EXPIRED: 'Hết hạn', SUPERSEDED: 'Đã thay thế',
};
export const CHANGE_LABEL: Record<string, string> = {INITIAL: 'INITIAL', NO_CHANGE: 'NO_CHANGE', CONFIG_ONLY: 'CONFIG_ONLY', NON_BREAKING: 'NON_BREAKING', BREAKING: 'BREAKING'};
export const GATE_LABEL: Record<string, string> = {READY_FOR_REVIEW: 'Sẵn sàng duyệt', REVIEW_REQUIRED: 'Cần phân loại (HITL)', READY_FOR_PUBLICATION: 'Sẵn sàng publish', BUSINESS_OWNER_REQUIRED: 'Thiếu Business owner'};
export const GATE_VARIANT: Record<string, StatusVariant> = {READY_FOR_REVIEW: 'neutral', REVIEW_REQUIRED: 'review', READY_FOR_PUBLICATION: 'success', BUSINESS_OWNER_REQUIRED: 'danger'};

export function groupCounts(items: readonly CandidateSummary[]): Record<GroupKey, number> {
  const counts: Record<GroupKey, number> = {pending: 0, approved: 0, published: 0, rejected: 0};
  for (const item of items) counts[groupOf(item.state)] += 1;
  return counts;
}

export function eligibilityCounts(assets: readonly CandidateAsset[]) {
  const counts = {ELIGIBLE: 0, NEEDS_REVIEW: 0, OUT_OF_SCOPE: 0} as Record<string, number>;
  for (const asset of assets) counts[asset.eligibility_state] = (counts[asset.eligibility_state] ?? 0) + 1;
  return counts;
}

export const isHitlPending = (asset: CandidateAsset) => asset.eligibility_state === 'NEEDS_REVIEW';
export const wasClassified = (asset: CandidateAsset) => Boolean(asset.review);
export const nextManifestVersion = (candidate: Pick<CandidateSummary, 'expected_manifest_version'>) => candidate.expected_manifest_version + 1;

export interface ConflictInfo {conflict: boolean; message: string}

/** Map a backend error code to an operator-facing Vietnamese message (and whether it is a stale-version conflict). */
export function describeFailure(code: string, status: number | null): ConflictInfo {
  if (code === 'M03-STALE-CANDIDATE') return {conflict: true, message: 'Candidate đã thay đổi bởi người khác (decision_version hoặc manifest đã đổi). Tải lại để xem phiên bản mới.'};
  const known: Record<string, string> = {
    'M03-ELIGIBILITY-REVIEW-REQUIRED': 'Còn asset NEEDS_REVIEW chưa được phân loại.',
    'M03-REVIEW-CONFLICT': 'Asset này đã được phân loại trước đó.',
    'M03-CANDIDATE-NOT-APPROVED': 'Candidate chưa được phê duyệt nên chưa thể publish.',
    'M03-PUBLICATION-GATE-FAILED': 'Điều kiện publish chưa đạt (discovery chưa thành công).',
    'M03-BINDING-INVALID': 'Nguồn hoặc cấu hình không còn hiệu lực để publish.',
    'M03-IDEMPOTENCY-CONFLICT': 'Khóa idempotency trùng với một yêu cầu khác nội dung.',
    BUSINESS_OWNER_REQUIRED: 'Thiếu Business owner của nguồn — bổ sung owner trước khi publish.',
    MANAGEMENT_FORBIDDEN: 'Phiên hiện tại không có quyền APPROVER hoặc DATA_STEWARD.',
  };
  return {conflict: status === 409 && !known[code], message: known[code] ?? `Backend từ chối yêu cầu (${code}${status ? ` · HTTP ${status}` : ''}).`};
}
