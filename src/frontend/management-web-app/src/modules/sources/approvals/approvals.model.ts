import {z} from 'zod';
import {apiGet, routes, type SessionIdentity} from '../../../shared/api';
import {POLL, POLLING_DEFAULTS} from '../../../shared/api/polling';
import type {StatusVariant} from '../../../shared/status/statusMap';
import {assetSchema} from '../detail/detail.model';

export {formatStamp, ELIGIBILITY, ELIGIBILITY_VARIANT, relativeTime} from '../detail/detail.model';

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
  {key: 'pending', label: 'Pending review', states: ['READY', 'PENDING_APPROVAL']},
  {key: 'approved', label: 'Approved, not published', states: ['APPROVED']},
  {key: 'published', label: 'Published', states: ['PUBLISHED']},
  {key: 'rejected', label: 'Rejected', states: ['REJECTED', 'NEEDS_CHANGES', 'EXPIRED', 'SUPERSEDED']},
] as const;
export type GroupKey = (typeof GROUPS)[number]['key'];

export const groupOf = (state: string): GroupKey => GROUPS.find(group => (group.states as readonly string[]).includes(state))?.key ?? 'rejected';

export const STATE_LABEL: Record<string, string> = {
  READY: 'Ready for review', PENDING_APPROVAL: 'Pending review', APPROVED: 'Approved', PUBLISHED: 'Published', REJECTED: 'Rejected', NEEDS_CHANGES: 'Changes requested', EXPIRED: 'Expired', SUPERSEDED: 'Superseded',
};
export const CHANGE_LABEL: Record<string, string> = {INITIAL: 'First version', NO_CHANGE: 'No changes', CONFIG_ONLY: 'Config changed', NON_BREAKING: 'Non-breaking change', BREAKING: 'Breaking change'};
export const GATE_LABEL: Record<string, string> = {READY_FOR_REVIEW: 'Ready for review', REVIEW_REQUIRED: 'Needs classification (HITL)', READY_FOR_PUBLICATION: 'Ready to publish', BUSINESS_OWNER_REQUIRED: 'Business owner missing'};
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
  if (code === 'M03-STALE-CANDIDATE') return {conflict: true, message: 'The candidate was changed by someone else (decision_version or manifest changed). Reload to see the new version.'};
  const known: Record<string, string> = {
    'M03-ELIGIBILITY-REVIEW-REQUIRED': 'Some NEEDS_REVIEW assets are still unclassified.',
    'M03-REVIEW-CONFLICT': 'This asset was already classified.',
    'M03-CANDIDATE-NOT-APPROVED': 'The candidate is not approved, so it cannot be published yet.',
    'M03-PUBLICATION-GATE-FAILED': 'Publish conditions not met (discovery did not succeed).',
    'M03-BINDING-INVALID': 'The source or configuration is no longer valid for publishing.',
    'M03-IDEMPOTENCY-CONFLICT': 'Idempotency key collides with a different request.',
    BUSINESS_OWNER_REQUIRED: 'The source has no Business owner — assign one before publishing.',
    MANAGEMENT_FORBIDDEN: 'The current session lacks the APPROVER or DATA_STEWARD role.',
  };
  return {conflict: status === 409 && !known[code], message: known[code] ?? `Backend rejected the request (${code}${status ? ` · HTTP ${status}` : ''}).`};
}
