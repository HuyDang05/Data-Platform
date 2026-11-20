import createClient from 'openapi-fetch';
import {z} from 'zod';
import type {paths} from './generated/schema';
import {connectorPageSchema, connectorSchema, dashboardSchema} from '../features/management/model';
import {runPageSchema, runSchema, sourcePageSchema, sourceSchema, type SourceCreateRequest} from '../features/sources/model';
import {assetPageSchema, assetSchema, candidatePageSchema, candidateSchema, genericPageSchema} from '../features/operations/model';
import {duplicateGroupPageSchema, entityResolutionPageSchema, layer2ArtifactPageSchema, layer2AssetPageSchema, layer2EntityPageSchema, layer2OverviewSchema, layer2PageSchema, layer2RunSchema, layer2StepPageSchema, normalizationAssignmentPageSchema, normalizationObservationPageSchema, normalizationPolicyPageSchema, platformHealthSchema, publicationArtifactPageSchema, schemaBaselinePageSchema} from '../features/layer2/model';
import {chunkArtifactPageSchema, decisionReceiptSchema, effectSchema, evidencePreviewSchema, layer2CapabilitiesSchema, manifestSchema, qualityReportSchema, qualitySessionSchema, reviewTaskPageSchema, reviewTaskSchema, semanticArtifactPageSchema} from '../features/layer2/qualityModel';
import {readManagementToken} from './qualityAuth';
import {m04OutputPageSchema, m04SummarySchema} from '../features/layer2/m04OutputModel';

const client = createClient<paths>({
  baseUrl: globalThis.location?.origin ?? 'http://localhost',
  fetch: (...args) => globalThis.fetch(...args),
});

const problemSchema = z.object({
  title: z.string().optional(),
  detail: z.unknown().optional(),
  status: z.number().optional(),
  code: z.string().optional(),
  correlation_id: z.string().optional(),
}).passthrough();

const actorHeaders = {'X-Organization-ID': 'thesis-org', 'X-Principal-ID': 'operator', 'X-Roles': 'PLATFORM_ADMIN'};

export class ManagementApiError extends Error {
  constructor(
    message: string,
    readonly code = 'MANAGEMENT_REQUEST_FAILED',
    readonly correlationId?: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = 'ManagementApiError';
  }
}

function toApiError(error: unknown, status?: number) {
  const parsed = problemSchema.safeParse(error);
  if (!parsed.success) return new ManagementApiError('Không thể đọc dữ liệu quản trị lúc này.');
  const detail = typeof parsed.data.detail === 'string'
    ? parsed.data.detail
    : Array.isArray(parsed.data.detail)
      ? parsed.data.detail.map(item => {
        if (!item || typeof item !== 'object') return String(item);
        const issue = item as {loc?: unknown[]; msg?: unknown};
        const location = Array.isArray(issue.loc) ? issue.loc.join('.') : '';
        return `${location ? `${location}: ` : ''}${String(issue.msg ?? 'Yêu cầu không hợp lệ')}`;
      }).join('; ')
      : parsed.data.title || 'Yêu cầu quản trị không thành công.';
  return new ManagementApiError(detail, parsed.data.code, parsed.data.correlation_id, status ?? parsed.data.status);
}

export async function getDashboard() {
  const {data, error} = await client.GET('/api/management/v1/dashboard', {params: {header: {'X-Organization-ID': actorHeaders['X-Organization-ID']}}});
  if (error || !data) throw toApiError(error);
  return dashboardSchema.parse(data);
}

export async function getConnectors() {
  const {data, error} = await client.GET('/api/management/v1/connectors');
  if (error || !data) throw toApiError(error);
  return connectorPageSchema.parse(data);
}

export async function getConnector(connectorKey: string) {
  const {data, error} = await client.GET('/api/management/v1/connectors/{connector_key}', {
    params: {path: {connector_key: connectorKey}},
  });
  if (error || !data) throw toApiError(error);
  return connectorSchema.parse(data);
}

export async function getSources() {
  const {data, error} = await client.GET('/api/management/v1/sources', {params: {header: actorHeaders}});
  if (error || !data) throw toApiError(error);
  return sourcePageSchema.parse(data);
}

export async function getSource(sourceId: string) {
  const {data, error} = await client.GET('/api/management/v1/sources/{source_id}', {params: {path: {source_id: sourceId}, header: {'X-Organization-ID': actorHeaders['X-Organization-ID']}}});
  if (error || !data) throw toApiError(error);
  return sourceSchema.parse(data);
}

export async function createSource(body: SourceCreateRequest) {
  const {data, error} = await client.POST('/api/management/v1/sources', {params: {header: {...actorHeaders, 'Idempotency-Key': crypto.randomUUID()}}, body});
  if (error || !data) throw toApiError(error);
  return sourceSchema.parse(data);
}

export async function requestRun(sourceId: string, kind: 'validate' | 'discover') {
  const path = kind === 'validate' ? '/api/management/v1/sources/{source_id}/actions/validate' : '/api/management/v1/sources/{source_id}/actions/discover';
  const request = kind === 'validate' ? client.POST(path, {params: {path: {source_id: sourceId}, header: {...actorHeaders, 'Idempotency-Key': crypto.randomUUID()}}}) : client.POST(path, {params: {path: {source_id: sourceId}, header: {...actorHeaders, 'Idempotency-Key': crypto.randomUUID()}}});
  const {data, error} = await request;
  if (error || !data) throw toApiError(error);
  return runSchema.parse(data);
}

export async function getRun(runId: string) {
  const {data, error} = await client.GET('/api/management/v1/runs/{run_id}', {params: {path: {run_id: runId}, header: {'X-Organization-ID': actorHeaders['X-Organization-ID']}}});
  if (error || !data) throw toApiError(error);
  return runSchema.parse(data);
}

export async function getRuns() { const {data,error}=await client.GET('/api/management/v1/runs',{params:{header:{'X-Organization-ID':actorHeaders['X-Organization-ID']}}}); if(error||!data) throw toApiError(error); return runPageSchema.parse(data); }
export async function cancelRun(runId:string) { const {data,error}=await client.POST('/api/management/v1/runs/{run_id}/actions/cancel',{params:{path:{run_id:runId},header:actorHeaders}}); if(error||!data) throw toApiError(error); return runSchema.parse(data); }
export async function retryRun(runId:string) { const {data,error}=await client.POST('/api/management/v1/runs/{run_id}/actions/retry',{params:{path:{run_id:runId},header:actorHeaders}}); if(error||!data) throw toApiError(error); return runSchema.parse(data); }
export async function getAssets() { const {data,error}=await client.GET('/api/management/v1/assets',{params:{header:actorHeaders}}); if(error||!data) throw toApiError(error); return assetPageSchema.parse(data); }
export async function getAsset(assetId:string) { const {data,error}=await client.GET('/api/management/v1/assets/{asset_id}',{params:{path:{asset_id:assetId},header:actorHeaders}}); if(error||!data) throw toApiError(error); return assetSchema.parse(data); }
export async function getCandidates() { const {data,error}=await client.GET('/api/management/v1/candidates',{params:{header:actorHeaders}}); if(error||!data) throw toApiError(error); return candidatePageSchema.parse(data); }
export async function getCandidate(candidateId:string) { const {data,error}=await client.GET('/api/management/v1/candidates/{candidate_id}',{params:{path:{candidate_id:candidateId},header:actorHeaders}}); if(error||!data) throw toApiError(error); return candidateSchema.parse(data); }
export async function reviewCandidateAsset(candidateId:string, assetId:string, decision:'ELIGIBLE'|'OUT_OF_SCOPE', reason:string, expectedVersion:number) { const {data,error}=await client.POST('/api/management/v1/candidates/{candidate_id}/assets/{asset_id}/review',{params:{path:{candidate_id:candidateId,asset_id:assetId},header:{...actorHeaders,'X-Roles':'DATA_STEWARD'}},body:{decision,reason,expected_version:expectedVersion}}); if(error||!data) throw toApiError(error); return candidateSchema.parse(data); }
export async function decideCandidate(candidateId:string, action:'approve'|'reject'|'request-changes', reason:string, expectedVersion:number) {
  const common={params:{path:{candidate_id:candidateId},header:{...actorHeaders,'X-Roles':'DATA_STEWARD'}},body:{reason,expected_version:expectedVersion}} as const;
  const response=action==='approve'?await client.POST('/api/management/v1/candidates/{candidate_id}/actions/approve',common):action==='reject'?await client.POST('/api/management/v1/candidates/{candidate_id}/actions/reject',common):await client.POST('/api/management/v1/candidates/{candidate_id}/actions/request-changes',common);
  if(response.error||!response.data) throw toApiError(response.error); return candidateSchema.parse(response.data);
}
export async function publishCandidate(candidateId:string, expectedVersion:number, reason:string) { const {data,error}=await client.POST('/api/management/v1/candidates/{candidate_id}/actions/publish',{params:{path:{candidate_id:candidateId},header:{...actorHeaders,'X-Roles':'DATA_STEWARD','Idempotency-Key':crypto.randomUUID()}},body:{reason,expected_version:expectedVersion}}); if(error||!data) throw toApiError(error); return data; }
export async function getAudit() { const {data,error}=await client.GET('/api/management/v1/audit',{params:{header:actorHeaders}}); if(error||!data) throw toApiError(error); return genericPageSchema.parse(data); }
export async function getManifests(sourceId:string) { const {data,error}=await client.GET('/api/management/v1/sources/{source_id}/manifests',{params:{path:{source_id:sourceId},header:actorHeaders}}); if(error||!data) throw toApiError(error); return genericPageSchema.parse(data); }

async function layer2Request(path: string, init?: RequestInit) {
  const headers = new Headers({...actorHeaders, 'Content-Type': 'application/json'});
  new Headers(init?.headers).forEach((value, key) => headers.set(key, value));
  const response = await fetch(path, {...init, headers});
  const body: unknown = await response.json().catch(() => ({}));
  if (!response.ok) throw toApiError(body, response.status);
  return body;
}

async function layer2V2Request(path: string, init?: RequestInit) {
  const token = readManagementToken();
  if (!token) throw new ManagementApiError('Cần bearer token đã được backend xác thực.', 'AUTH_REQUIRED', undefined, 401);
  const headers = new Headers({Authorization: `Bearer ${token}`, 'Content-Type': 'application/json'});
  new Headers(init?.headers).forEach((value, key) => headers.set(key, value));
  const response = await fetch(path, {...init, headers});
  const body: unknown = await response.json().catch(() => ({}));
  if (!response.ok) throw toApiError(body, response.status);
  return body;
}

export async function getLayer2Overview() { return layer2OverviewSchema.parse(await layer2Request('/api/management/v1/layer2/overview')); }
export async function getLayer2Capabilities() { return layer2CapabilitiesSchema.parse(await layer2Request('/api/management/v1/layer2/capabilities')); }
export async function getSemanticArtifacts() { return semanticArtifactPageSchema.parse(await layer2Request('/api/management/v1/layer2/semantics')); }
export async function getChunkArtifacts() { return chunkArtifactPageSchema.parse(await layer2Request('/api/management/v1/layer2/chunks')); }
export async function getLayer2Runs() { return getAllLayer2Pages('/api/management/v1/layer2/runs', value => layer2PageSchema.parse(value)); }
export async function getLayer2Run(runId: string) { return layer2RunSchema.parse(await layer2Request(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}`)); }
async function getAllLayer2Pages<T>(path: string, parse: (value: unknown) => {items: T[]; next_cursor?: string | null}) {
  const items: T[] = [];
  let cursor: string | null | undefined;
  do {
    const separator = path.includes('?') ? '&' : '?';
    const suffix = `${separator}page_size=200${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`;
    const page = parse(await layer2Request(`${path}${suffix}`));
    items.push(...page.items);
    cursor = page.next_cursor;
  } while (cursor);
  return {items, next_cursor: null};
}
export async function getLayer2RunSteps(runId: string) { return getAllLayer2Pages(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/steps`, value => layer2StepPageSchema.parse(value)); }
export async function getLayer2RunAssets(runId: string) { return getAllLayer2Pages(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/assets`, value => layer2AssetPageSchema.parse(value)); }
export async function getLayer2RunOutputs(runId: string) { return getAllLayer2Pages(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/outputs`, value => layer2ArtifactPageSchema.parse(value)); }
export async function getLayer2Entities(includeHistory = false) { return layer2EntityPageSchema.parse(await layer2Request(`/api/management/v1/layer2/entities?include_history=${includeHistory}`)); }
export async function controlLayer2Run(runId: string, action: 'retry' | 'restart' | 'cancel') { return layer2Request(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/actions/${action}`, {method: 'POST'}); }
export async function deleteLayer2Process(runId: string) { return layer2Request(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}`, {method: 'DELETE'}); }
export async function processLayer2Manifest(manifestId: string) { return layer2Request(`/api/management/v1/layer2/manifests/${encodeURIComponent(manifestId)}/actions/process`, {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}}); }
export async function getNormalizationPolicies() { return normalizationPolicyPageSchema.parse(await layer2Request('/api/management/v1/layer2/normalization/policies')); }
export async function createNormalizationPolicy(body: {kind: string; policy: Record<string, unknown>; change_reason: string}) { return layer2Request('/api/management/v1/layer2/normalization/policies', {method: 'POST', body: JSON.stringify(body)}); }
export async function activateNormalizationPolicy(kind: string, policyId: string, version: string) { return layer2Request(`/api/management/v1/layer2/normalization/policies/${encodeURIComponent(kind)}/${encodeURIComponent(policyId)}/versions/${encodeURIComponent(version)}/activate`, {method: 'POST'}); }
export async function getNormalizationAssignments() { return normalizationAssignmentPageSchema.parse(await layer2Request('/api/management/v1/layer2/normalization/assignments')); }
export async function createNormalizationAssignment(body: Record<string, string>) { return layer2Request('/api/management/v1/layer2/normalization/assignments', {method: 'POST', body: JSON.stringify(body)}); }
export async function getSchemaBaselines() { return schemaBaselinePageSchema.parse(await layer2Request('/api/management/v1/layer2/normalization/schema-baselines')); }
export async function decideSchemaBaseline(baselineId: string, action: 'accept' | 'reject') { return layer2Request(`/api/management/v1/layer2/normalization/schema-baselines/${encodeURIComponent(baselineId)}/actions/${action}`, {method: 'POST'}); }
export async function getNormalizationObservations() { return normalizationObservationPageSchema.parse(await layer2Request('/api/management/v1/layer2/normalization/observations')); }
export async function getNormalizationDuplicateGroups() { return duplicateGroupPageSchema.parse(await layer2Request('/api/management/v1/layer2/normalization/duplicate-groups')); }
export async function getEntityResolutionCollection(collection: string) { return entityResolutionPageSchema.parse(await layer2Request(`/api/management/v1/layer2/entity-resolution/${encodeURIComponent(collection)}`)); }
export type EntityResolutionReadinessItem = {
  run_id: string; source_id: string | null; source_display_name: string | null;
  manifest_id: string | null; manifest_version: number | null; run_state: string;
  m04_total: number; m04_succeeded: number; m04_failed: number;
  m05_total: number; m05_started: number; m05_succeeded?: number; m05_pending?: number; resumable?: boolean;
  ready: boolean; blocking_reason: string | null;
};
export async function getEntityResolutionReadiness() {
  return layer2Request('/api/management/v1/layer2/entity-resolution/readiness') as Promise<{items: EntityResolutionReadinessItem[]; minimum_sources: number; ready_sources: number}>;
}
export type EntityResolutionStepCounts = {steps: number; succeeded: number; running: number; queued: number; not_started?: number; failed: number};
export type EntityResolutionProgressStep = {
  step_run_id: string; asset_id: string; asset_display_name: string; state: string; attempt: number;
  workload_outputs: number | null; members: number | null; out_of_scope: Record<string, number>;
  error_code: string | null; error_message: string | null;
};
export type EntityResolutionProgressRun = {
  run_id: string; source_id: string | null; source_display_name: string | null;
  summary: EntityResolutionStepCounts; workload_total: number; workload_done: number; members: number; percent: number;
  running_steps: EntityResolutionProgressStep[]; failed_steps: EntityResolutionProgressStep[]; steps: EntityResolutionProgressStep[];
  estimate?: {remaining_seconds: number | null; queued_behind_other_sources?: boolean; records_per_minute?: number};
};
export type EntityResolutionProgress = {
  state: 'NOT_STARTED' | 'WAITING_FOR_START' | 'RUNNING' | 'RUNNING_WITH_FAILURES' | 'SUCCEEDED' | 'FAILED';
  percent: number; steps: EntityResolutionStepCounts; workload_total: number; workload_done: number;
  totals: Record<'members' | 'entities' | 'candidates' | 'decisions' | 'review_requirements' | 'relations', number | null>;
  out_of_scope: Record<string, number>; purged_blocks: Record<string, number>;
  estimate: {remaining_seconds: number | null; partial?: boolean; unknown_sources?: string[]; observed_seconds?: number; records_per_minute?: number};
  runs: EntityResolutionProgressRun[];
};
export async function getEntityResolutionProgress() {
  return layer2Request('/api/management/v1/layer2/entity-resolution/progress') as Promise<EntityResolutionProgress>;
}
export type ExplorerStatus = {
  state: 'IDLE' | 'BUILDING' | 'READY' | 'ERROR'; refreshing: boolean; stage: string;
  done: number; total: number; error: string | null; elapsed_seconds: number; built_at: string | null;
};
export type EntityCard = {
  entity_id: string; entity_type: string; title: string; subtitle: string | null; member_count: number;
  sources: string[]; assets: string[]; relation_counts: Record<string, number>; in_review: boolean; version: number;
  relation_summary?: {type: string; direction: 'IN' | 'OUT'; count: number}[];
  golden?: GoldenAttribute[]; mentions?: MentionEvidence[];
};
export type GoldenAttribute = {
  role: string; canonical_path: string | null; value: string | null; selected_member: string;
  contributors: number; distinct_values: number; rule: string | null;
};
export type MentionEvidence = {
  mention_type: string | null; document_name: string | null; reading_order: number | null; text: string | null; value: string | null;
};
export type MatchedValue = {left_role: string; right_role: string; value: string};
export type ExplorerMember = {
  member_id: string; entity_type: string; source_display_name: string | null; asset_display_name: string | null;
  values: Record<string, string>; states: Record<string, string>; references: Record<string, string[]>;
  record?: {fields: Record<string, {state: string; value: unknown}>; completeness: string} | null;
  mention?: MentionEvidence;
};
export type LinkDecision = {
  zone: string; reason_codes: string[]; score_bp: number | null; conflicts: {code: string; severity: string}[];
  matched: MatchedValue[]; blocks: string[]; members?: string[]; member?: string; other_member?: string; other?: string;
  other_card?: EntityCard;
};
export type ReviewStatus = 'PENDING' | 'APPROVED' | 'REJECTED' | 'MIXED';
export type ReviewDecisionView = {action: 'APPROVE' | 'REJECT'; actor_id: string | null; note: string | null; decided_at: string | null; relation_id: string | null};
export type ExplorerReview = {
  review_requirement_id: string; candidate_kind: string | null; relation_type: string | null; reason_codes: string[];
  members: string[]; entities: (string | null)[]; matched: MatchedValue[]; requirement_count?: number;
  requirement_ids?: string[]; status?: ReviewStatus; decision?: ReviewDecisionView | null;
  sides: {member: ExplorerMember; entity: EntityCard | null}[];
};
export type EntityDetail = EntityCard & {
  golden: GoldenAttribute[]; members: ExplorerMember[]; linking: LinkDecision[];
  relations: {type: string; direction: 'IN' | 'OUT'; total: number; items: EntityCard[]}[];
  near_misses: LinkDecision[]; near_miss_total: number; reviews: ExplorerReview[];
};
export type ExplorerSummary = {
  status: ExplorerStatus;
  sources?: {source_display_name: string; data_kind: string | null; assets: number; records: number; members: number}[];
  members_by_type?: Record<string, number>; entities_by_type?: Record<string, number>;
  size_distribution?: Record<string, Record<string, number>>; merged_entities_by_type?: Record<string, number>;
  relations_by_type?: Record<string, number>; decisions_by_zone?: Record<string, number>; decision_reasons?: Record<string, number>;
  reviews?: number; reviews_pending?: number; reviews_approved?: number; reviews_rejected?: number; review_requirements?: number; out_of_scope?: Record<string, number>; out_of_scope_by_asset?: Record<string, Record<string, number>>;
  cross_source?: {entities_mentioned_in_documents: number; documents_linked_to_records: number};
  showcase?: EntityCard[];
};
export type ExplorerPage<T> = {status: ExplorerStatus; items: T[]; total: number; next_offset: number | null; counts?: Record<string, number>};
const explorerBase = '/api/management/v1/layer2/entity-resolution/explorer';
export async function getEntityExplorerSummary() { return layer2Request(`${explorerBase}/summary`) as Promise<ExplorerSummary>; }
export async function getEntityExplorerEntities(params: {entityType?: string; q?: string; facet?: string; offset?: number; limit?: number}) {
  const query = new URLSearchParams();
  if (params.entityType) query.set('entity_type', params.entityType);
  if (params.q) query.set('q', params.q);
  if (params.facet) query.set('facet', params.facet);
  query.set('offset', String(params.offset ?? 0));
  query.set('limit', String(params.limit ?? 25));
  return layer2Request(`${explorerBase}/entities?${query.toString()}`) as Promise<ExplorerPage<EntityCard>>;
}
export async function getEntityExplorerEntity(entityId: string) { return layer2Request(`${explorerBase}/entities/${encodeURIComponent(entityId)}`) as Promise<EntityDetail>; }
export async function getEntityExplorerReviews(offset = 0, limit = 10, status?: ReviewStatus) {
  const query = new URLSearchParams({offset: String(offset), limit: String(limit)});
  if (status) query.set('status', status);
  return layer2Request(`${explorerBase}/reviews?${query.toString()}`) as Promise<ExplorerPage<ExplorerReview>>;
}
export type ReviewDecisionResult = {action: string; requirements: number; created: number; relations_created: number; review: ExplorerReview | null};
export async function decideEntityReview(reviewRequirementId: string, action: 'APPROVE' | 'REJECT', note?: string) {
  return layer2Request(`/api/management/v1/layer2/entity-resolution/reviews/${encodeURIComponent(reviewRequirementId)}/decision`, {method: 'POST', body: JSON.stringify({action, note: note?.trim() || null})}) as Promise<ReviewDecisionResult>;
}

// --- L2-M06 semantic enrichment -------------------------------------------
const semanticBase = '/api/management/v1/layer2/semantic-enrichment';
export type SemanticReadinessItem = {
  run_id: string; source_id: string | null; source_display_name: string | null; run_state: string; policy_id: string;
  m05_total: number; m05_succeeded: number; m06_total: number; m06_pending: number; m06_succeeded: number;
  start_mode: 'OPEN_GATE' | 'EXTEND_RUN' | 'RERUN_M06' | null; ready: boolean; blocking_reason: string | null;
  can_refresh_m05?: boolean;
};
export type SemanticModelInfo = {
  status: 'DISABLED' | 'KEY_MISSING' | 'CONFIGURED'; provider?: string; model?: string; mode: string;
  requests_per_minute?: number; daily_request_limit?: number; max_calls_per_step?: number;
  usage?: Record<string, number>;
};
export type SemanticReadiness = {
  available: boolean; mode: string; model?: SemanticModelInfo; items: SemanticReadinessItem[]; ready_sources: number;
  bindings: {kind: string; object_id: string; version: number; checksum: string; state: string; current: boolean}[];
};
export type SemanticProgressStep = {
  step_run_id: string; asset_id: string; asset_display_name: string; state: string; attempt: number;
  error_code: string | null; error_message: string | null; artifacts?: number | null;
  by_kind?: Record<string, number>; by_disposition?: Record<string, number>;
};
export type SemanticProgress = {
  state: 'NOT_STARTED' | 'WAITING_FOR_START' | 'RUNNING' | 'RUNNING_WITH_FAILURES' | 'SUCCEEDED' | 'FAILED';
  percent: number; steps: EntityResolutionStepCounts;
  artifacts_by_kind: Record<string, number>; artifacts_by_disposition: Record<string, number>;
  artifacts_by_tier?: Record<string, number>; model?: SemanticModelInfo;
  runs: {run_id: string; source_display_name: string | null; percent: number; summary: Record<string, number>; steps: SemanticProgressStep[]}[];
};
export type SemanticSummary = {
  artifacts: number; by_kind: Record<string, number>; by_disposition: Record<string, number>;
  by_kind_disposition: Record<string, number>; by_semantic_key: Record<string, number>;
  by_tier?: Record<string, number>; model?: SemanticModelInfo;
  policy: {object_id: string; version: number; checksum: string; rule_pack: string | null; topics: string[]; claims: string[]; document_types: string[]; first_response_sla: Record<string, number> | null} | null;
};
export type SemanticReference = {owner?: string | null; object_kind?: string | null; object_id: string | null; label: string | null; kind?: string | null};
export type M06ArtifactItem = {
  artifact_id: string; logical_id: string; version: number; kind: string; semantic_key: string; disposition: string;
  reason_codes: string[]; score_bp: number | null; calibration_state: string | null;
  subject: SemanticReference; object: SemanticReference | null; linked_entity: SemanticReference | null;
  value: unknown; processors?: string[] | null; details: Record<string, string>;
  evidence: {owner: string | null; kind: string | null; object_id: string | null; support_role: string | null}[];
  evidence_count: number; created_at: string | null;
};
export async function getSemanticReadiness() { return layer2Request(`${semanticBase}/readiness`) as Promise<SemanticReadiness>; }
export async function getSemanticProgress() { return layer2Request(`${semanticBase}/progress`) as Promise<SemanticProgress>; }
export async function getSemanticSummary() { return layer2Request(`${semanticBase}/summary`) as Promise<SemanticSummary>; }
export async function getM06Artifacts(params: {kind?: string; disposition?: string; key?: string; subject?: string; offset?: number; limit?: number}) {
  const query = new URLSearchParams();
  if (params.kind) query.set('kind', params.kind);
  if (params.disposition) query.set('disposition', params.disposition);
  if (params.key) query.set('key', params.key);
  if (params.subject) query.set('subject', params.subject);
  query.set('offset', String(params.offset ?? 0));
  query.set('limit', String(params.limit ?? 25));
  return layer2Request(`${semanticBase}/artifacts?${query.toString()}`) as Promise<{items: M06ArtifactItem[]; total: number; next_offset: number | null}>;
}
export async function startSemanticEnrichment(runIds: string[], options: {refreshEntityResolution?: boolean} = {}) {
  const body = options.refreshEntityResolution ? {run_ids: runIds, refresh_entity_resolution: true} : {run_ids: runIds};
  return layer2Request(`${semanticBase}/actions/start`, {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}, body: JSON.stringify(body)}) as Promise<{run_ids: string[]; extended: {from_run_id: string; run_id: string}[]; dispatched_steps: number; outcome: string}>;
}

// Enriched profiles: one entity or one document with everything M05/M06 know about it.
export type ProfileEntityCard = {entity_id: string; entity_type: string; title: string; subtitle: string | null; sources: string[]; golden?: {role: string; value: string | null}[]};
export type ProfileMention = {
  asset_id: string; identifier: string | null; aliases: string[]; line: number | null; text: string | null;
  via_entity?: ProfileEntityCard; direct?: boolean; linked?: ProfileEntityCard[];
};
export type ProfileDocument = {
  asset_id: string; document_name: string; document_type: M06ArtifactItem | null; topics: M06ArtifactItem[]; claims: M06ArtifactItem[];
  summary: M06ArtifactItem | null; artifacts: number; accepted: number; review_required: number; mentions?: ProfileMention[];
};
export type EntityProfile = {
  kind: 'ENTITY'; entity: ProfileEntityCard; facts: M06ArtifactItem[];
  related: {relation_type: string; direction: string; entity: ProfileEntityCard; relation_artifact: M06ArtifactItem | null; facts: M06ArtifactItem[]}[];
  documents: ProfileDocument[];
};
export type DocumentProfile = {kind: 'DOCUMENT'; document: ProfileDocument; mentions: ProfileMention[]};
export type ProfileHit = {kind: 'ENTITY' | 'DOCUMENT'; id: string; title: string; subtitle: string | null; entity_type?: string};
export async function searchSemanticProfiles(q: string) {
  return layer2Request(`${semanticBase}/profiles/search?q=${encodeURIComponent(q)}`) as Promise<{items: ProfileHit[]; explorer_ready: boolean}>;
}
export async function getEntityProfile(entityId: string) {
  return layer2Request(`${semanticBase}/profiles/entities/${encodeURIComponent(entityId)}`) as Promise<EntityProfile>;
}
export async function getDocumentProfile(assetId: string) {
  return layer2Request(`${semanticBase}/profiles/documents/${encodeURIComponent(assetId)}`) as Promise<DocumentProfile>;
}
export async function startEntityResolution(runIds: string[]) {
  return layer2Request('/api/management/v1/layer2/entity-resolution/actions/start', {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}, body: JSON.stringify({run_ids: runIds})});
}
export async function evaluateEntityResolutionPolicy(body: Record<string, unknown>) { return layer2Request('/api/management/v1/layer2/entity-resolution/evaluations', {method: 'POST', body: JSON.stringify(body)}); }
export async function promoteEntityResolutionSegment(body: Record<string, unknown>) { return layer2Request('/api/management/v1/layer2/entity-resolution/promotions', {method: 'POST', body: JSON.stringify(body)}); }
export async function getLayer2PlatformHealth() { return platformHealthSchema.parse(await layer2Request('/api/management/v1/layer2/platform-health')); }
export async function getPublicationArtifacts() { return publicationArtifactPageSchema.parse(await layer2Request('/api/management/v1/layer2/artifacts')); }
export async function reconcileLayer2Publication(dryRun = true) { return layer2Request('/api/management/v1/layer2/operations/reconciliation', {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}, body: JSON.stringify({dry_run: dryRun, confirm: !dryRun})}); }
export async function createLayer2Backup() { return layer2Request('/api/management/v1/layer2/operations/backups', {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}, body: JSON.stringify({confirm: true})}); }
export async function runLayer2RestoreDrill(backupId: string) { return layer2Request(`/api/management/v1/layer2/operations/backups/${encodeURIComponent(backupId)}/restore-drill`, {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}, body: JSON.stringify({confirm: true})}); }

export async function getQualitySession() { return qualitySessionSchema.parse(await layer2V2Request('/api/management/v2/layer2/session')); }
export async function getReviewTasks(organizationId: string, cursor?: string) { const query = new URLSearchParams({organization_id: organizationId, limit: '50'}); if (cursor) query.set('cursor', cursor); return reviewTaskPageSchema.parse(await layer2V2Request(`/api/management/v2/layer2/review-tasks?${query}`)); }
export async function getReviewTask(organizationId: string, taskId: string, version?: number) { const query = new URLSearchParams({organization_id: organizationId}); if (version) query.set('version', String(version)); return reviewTaskSchema.parse(await layer2V2Request(`/api/management/v2/layer2/review-tasks/${encodeURIComponent(taskId)}?${query}`)); }
export async function getReviewEvidence(organizationId: string, taskId: string) { const query = new URLSearchParams({organization_id: organizationId}); return evidencePreviewSchema.parse(await layer2V2Request(`/api/management/v2/layer2/review-tasks/${encodeURIComponent(taskId)}/evidence-preview?${query}`)); }
export async function changeReviewLease(taskId: string, operation: 'claim'|'renew'|'release', body: {organization_id: string; expected_task_version: number; lease_id: string}) { return reviewTaskSchema.parse(await layer2V2Request(`/api/management/v2/layer2/review-tasks/${encodeURIComponent(taskId)}/${operation}`, {method: 'POST', body: JSON.stringify(body)})); }
export async function submitReviewDecision(taskId: string, idempotencyKey: string, body: Record<string, unknown>) { return decisionReceiptSchema.parse(await layer2V2Request(`/api/management/v2/layer2/review-tasks/${encodeURIComponent(taskId)}/decisions`, {method: 'POST', headers: {'Idempotency-Key': idempotencyKey}, body: JSON.stringify(body)})); }
export async function getReviewEffect(organizationId: string, outcomeId: string) { const query = new URLSearchParams({organization_id: organizationId}); return effectSchema.parse(await layer2V2Request(`/api/management/v2/layer2/review-effects/${encodeURIComponent(outcomeId)}?${query}`)); }
export async function getQualityReport(organizationId: string, reportId: string) { const query = new URLSearchParams({organization_id: organizationId}); return qualityReportSchema.parse(await layer2V2Request(`/api/management/v2/layer2/quality-reports/${encodeURIComponent(reportId)}?${query}`)); }
export async function getQualityManifest(organizationId: string, manifestId: string) { const query = new URLSearchParams({organization_id: organizationId}); return manifestSchema.parse(await layer2V2Request(`/api/management/v2/layer2/manifests/${encodeURIComponent(manifestId)}?${query}`)); }
export async function reconcileQualityPublication(publicationKey: string, idempotencyKey: string, body: {organization_id: string; active_generation: number; cancelled: boolean}) { return layer2V2Request(`/api/management/v2/layer2/publication-intents/${encodeURIComponent(publicationKey)}/reconcile`, {method: 'POST', headers: {'Idempotency-Key': idempotencyKey}, body: JSON.stringify(body)}); }
export async function revokeQualityManifest(manifestId: string, idempotencyKey: string, body: {organization_id: string; expected_manifest_version: number; reason_code: string; incident_ref: string}) { return layer2V2Request(`/api/management/v2/layer2/manifests/${encodeURIComponent(manifestId)}/revoke`, {method: 'POST', headers: {'Idempotency-Key': idempotencyKey}, body: JSON.stringify(body)}); }
export async function getLayer2RunOutputsByModule(runId: string, module: string) { return getAllLayer2Pages(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/outputs?module=${encodeURIComponent(module)}`, value => layer2ArtifactPageSchema.parse(value)); }
export async function getM04OutputPage(runId: string, artifactId: string, cursor: string | null, pageSize: number, includeSource = false) {
  const query = new URLSearchParams({page_size: String(pageSize)});
  if (cursor) query.set('cursor', cursor);
  if (includeSource) query.set('include_source', 'true');
  return m04OutputPageSchema.parse(await layer2Request(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/outputs/${encodeURIComponent(artifactId)}/normalized-outputs?${query.toString()}`));
}
export async function getM04OutputSummary(runId: string, artifactId: string) { return m04SummarySchema.parse(await layer2Request(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/outputs/${encodeURIComponent(artifactId)}/normalized-summary`)); }
export async function getM04Observations(runId: string, assetId: string) { return normalizationObservationPageSchema.parse(await layer2Request(`/api/management/v1/layer2/normalization/observations?run_id=${encodeURIComponent(runId)}&asset_id=${encodeURIComponent(assetId)}&page_size=200`)); }

// --- L2-M07 chunking & embedding -------------------------------------------
const chunkingBase = '/api/management/v1/layer2/chunking-embedding';
export type ChunkingReadinessItem = {
  run_id: string; source_id: string | null; source_display_name: string | null; run_state: string; policy_id: string;
  documents: number; m06_total: number; m06_succeeded: number; m07_total: number; m07_succeeded: number;
  start_mode: 'OPEN_GATE' | 'EXTEND_RUN' | 'RERUN_M07' | null; ready: boolean; blocking_reason: string | null;
};
export type DenseProfile = {
  ready: boolean; reason?: string | null; execution_kind?: string; profile_id?: string; fingerprint?: string; dimension?: number;
  model_id?: string; revision?: string; device?: string; dtype?: string; loaded?: boolean;
};

export type ChunkingProfiles = {
  lexical: {execution_kind: string; tokenizer: string | null; ready: boolean};
  dense: DenseProfile | null;
};
export type ChunkingPolicy = {
  policy_id: string; version: number; checksum: string; input_mode: string; asset_scope: string;
  chunk: {min_tokens: number; target_tokens: number; hard_max_tokens: number; overlap_tokens: number; max_header_tokens?: number} | null;
  tokenizer: string | null; analyzer_root: string; synonym_groups: number; masking: string[];
};
export type ChunkingReadiness = {
  available: boolean; policy: ChunkingPolicy | null; profiles: ChunkingProfiles | null;
  items: ChunkingReadinessItem[]; ready_sources: number;
};
export type EmbeddingSet = {
  embedding_set_id: string; execution_kind: string; profile_id: string; profile_fingerprint: string;
  representation: 'SPARSE_BM25' | 'DENSE_FLOAT32_L2'; dimension: number; chunk_set_ids: string[];
  vector_count: number; collection_root: string; sealed_at: string; terms?: number | null;
};
export type ChunkingProgressStep = {
  step_run_id: string; asset_id: string; asset_display_name: string; state: string; attempt: number;
  error_code: string | null; error_message: string | null; chunks?: number | null; excluded?: number | null;
  tokens?: number | null; chunk_set_id?: string | null;
};
export type ChunkingProgress = {
  state: 'NOT_STARTED' | 'WAITING_FOR_START' | 'RUNNING' | 'RUNNING_WITH_FAILURES' | 'SUCCEEDED' | 'FAILED';
  percent: number; steps: EntityResolutionStepCounts; totals: Record<string, number>;
  embedding_sets: Record<string, EmbeddingSet>;
  runs: {run_id: string; source_display_name: string | null; percent: number; summary: Record<string, number>; steps: ChunkingProgressStep[]}[];
};
export type ChunkLabels = {document_type?: string | null; topics?: string[]; claims?: string[]; policies?: string[]; mentions?: Record<string, number>};
export type ChunkingSummary = {
  documents: number; chunks: number; excluded: number; tokens: number; under_min: number; masked: number;
  with_context: number; chunks_per_document: Record<string, number>;
  stored: Record<string, number>; embedding_sets: Record<string, EmbeddingSet>; profiles: ChunkingProfiles;
};
export type ChunkedDocument = {
  asset_id: string | null; display_name: string; chunk_set_id: string; chunks: number; excluded: number; tokens: number;
  under_min: number; masked: number; elements: number; header_dependencies: number; input_mode: string | null;
  labels: ChunkLabels;
};
export type ChunkLine = {element_id: string; line_number: number; role: 'PRIMARY' | 'OVERLAP' | 'DEPENDENCY_CONTEXT'; text: string; masked: number};
export type ChunkItem = {
  chunk_id: string; chunk_set_id: string; ordinal: number; input_mode: string; token_count: number; context_token_count: number;
  under_min_reason: string | null; oversized: boolean; content_state: string; section_path: string[];
  labels: ChunkLabels | null; line_range: [number, number] | null; text: string; header: string;
  stats?: {token_count: number; primary_tokens: number; context_tokens: number; header_tokens: number; masked: number; citation_coverage_bp: number; source_coverage_bp: number};
  lines?: ChunkLine[]; citation_coverage_bp?: number;
  citation_segments?: {start: number; end: number; kind: string; element_id: string | null}[];
};
export type ChunkSetDetail = {
  chunk_set_id: string; display_name: string | null; asset_id: string | null; input_mode: string | null; labels: ChunkLabels | null;
  summary: Record<string, unknown> | null; manifest: Record<string, unknown>;
  chunks: ChunkItem[]; exclusions: {line_number: number; reason_code: string; element_id: string; character_count: number}[];
};
export type ChunkSearchMode = 'LEXICAL' | 'DENSE' | 'HYBRID';
export type ChunkSearchHit = {
  rank: number; chunk_id: string; chunk_set_id: string; score: number; lexical_score: number | null; dense_score: number | null;
  matched_terms: string[]; display_name: string | null; asset_id: string | null; line_range: [number, number] | null;
  labels: ChunkLabels | null; text: string | null; token_count: number | null;
};
export type ChunkSearchResult = {
  query: string; mode: ChunkSearchMode; available_modes: ChunkSearchMode[]; reason: string | null; reason_message: string | null;
  unknown_terms: string[]; hits: ChunkSearchHit[];
};
export async function getChunkingReadiness() { return layer2Request(`${chunkingBase}/readiness`) as Promise<ChunkingReadiness>; }
export async function getChunkingProgress() { return layer2Request(`${chunkingBase}/progress`) as Promise<ChunkingProgress>; }
export async function getChunkingSummary() { return layer2Request(`${chunkingBase}/summary`) as Promise<ChunkingSummary>; }
export async function getChunkedDocuments(params: {q?: string; offset?: number; limit?: number}) {
  const query = new URLSearchParams({offset: String(params.offset ?? 0), limit: String(params.limit ?? 25)});
  if (params.q) query.set('q', params.q);
  return layer2Request(`${chunkingBase}/documents?${query.toString()}`) as Promise<{items: ChunkedDocument[]; total: number; next_offset: number | null}>;
}
export async function getChunkSet(chunkSetId: string) { return layer2Request(`${chunkingBase}/chunk-sets/${encodeURIComponent(chunkSetId)}`) as Promise<ChunkSetDetail>; }
export async function getChunk(chunkId: string) { return layer2Request(`${chunkingBase}/chunks/${encodeURIComponent(chunkId)}`) as Promise<ChunkItem & {display_name: string | null}>; }
export async function searchChunks(q: string, mode: ChunkSearchMode, limit = 10) {
  const query = new URLSearchParams({q, mode, limit: String(limit)});
  return layer2Request(`${chunkingBase}/search?${query.toString()}`) as Promise<ChunkSearchResult>;
}
export async function startChunkingEmbedding(runIds: string[]) {
  return layer2Request(`${chunkingBase}/actions/start`, {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}, body: JSON.stringify({run_ids: runIds})}) as Promise<{run_ids: string[]; extended: {from_run_id: string; run_id: string}[]; dispatched_steps: number; outcome: string}>;
}
export async function buildChunkingIndex() {
  return layer2Request(`${chunkingBase}/actions/build-index`, {method: 'POST'}) as Promise<{documents: number; chunk_sets: number; chunks: number; stale_chunk_sets: number; lexical: EmbeddingSet | null; dense: EmbeddingSet | null; dense_configured: boolean}>;
}

// -- L2-M08 quality review (thesis) ---------------------------------------------
const qualityBase = '/api/management/v1/layer2/quality-review';
export type QualityGate = 'PASS' | 'REVIEW_REQUIRED' | 'FAIL';
export type QualityRule = {
  rule_id: string; name: string; dimension: string; blocking: boolean; waiver_policy: string; weight: number;
  scope: string; description: string;
};
export type QualityEvaluation = {
  report_id: string; gate: QualityGate; content_score_bp: number | null; manifest_id: string | null;
  manifest_version: number | null; completeness: string | null; reason_code: string | null; evaluated_at: string;
};
export type QualityProgress = {
  run_id: string; state: 'RUNNING' | 'SUCCEEDED' | 'FAILED'; phase: string; done: number | null; total: number | null;
  percent: number; started_at: string; updated_at: string; elapsed_seconds: number; gate: QualityGate | null; error: string | null;
};
export type QualityReadinessItem = {
  run_id: string; root_run_id: string; source_display_name: string | null; run_state: string; policy_id: string;
  unit_kind: 'DOCUMENTS' | 'RECORDS' | 'MIXED' | null; documents: number; record_collections: number;
  inputs: Record<string, {total: number; succeeded: number}>;
  m07_total: number; m07_succeeded: number; m08_state: string | null; m08_reason: string | null;
  start_mode: 'OPEN_GATE' | 'EXTEND_RUN' | 'RERUN_M08' | null; ready: boolean; blocking_reason: string | null;
  evaluation: QualityEvaluation | null; progress?: QualityProgress | null;
};
export type QualityReadiness = {
  available: boolean; ready_runs: number; items: QualityReadinessItem[];
  bundle: {bundle_id: string; checksum: string; rules: QualityRule[]; thresholds: {fail_below_bp: number; pass_from_bp: number}} | null;
};
export type QualityRuleOutcome = {
  rule_id: string; name: string; target: string; status: 'PASS' | 'WARN' | 'FAIL' | 'NOT_APPLICABLE' | 'ERROR';
  message: string; expected: number | null; valid: number | null; score_bp: number | null; proof: string | null;
  evidence: string[]; evidence_count: number; failures: string[]; failure_count: number;
  measures: Record<string, unknown>; blocking: boolean; waiver_policy: string; dimension: string;
};
export type QualityDocument = {
  asset_id: string; display_name: string | null; score_bp: number; gate: QualityGate; reasons: string[];
  statuses: Record<string, string>; failed_rules: string[]; dimension_scores: Record<string, number>;
  semantic: Record<string, number>; chunks: number; unit_kind?: 'DOCUMENT' | 'RECORDS'; records?: number;
  semantic_results?: number; by_processor?: Record<string, Record<string, number>>; cross_source_pending?: number;
};
export type QualityReport = QualityEvaluation & {
  run_id: string; root_run_id: string; snapshot_id: string; policy_id: string; reasons: string[];
  mean_score_bp: number | null; run_score_bp: number; documents: QualityDocument[]; document_gates: Record<string, number>;
  run_rules: QualityRuleOutcome[]; receipt_rules: QualityRuleOutcome[]; rule_summary: Record<string, Record<string, number>>;
  manifest_stats: Record<string, number>; thresholds: {fail_below_bp: number; pass_from_bp: number};
  bundle: {id: string; checksum: string; rules: QualityRule[]};
  input: {output_set_checksum: string; documents: number; other_assets: number; record_collections?: number;
    records?: number; semantic_results?: number;
    embedding_sets: {kind: string; embedding_set_id: string; execution_kind: string; dimension: number; vector_count: number}[]};
};
export type QualityManifestEntry = {
  logical_id: string; artifact_id: string; version: number; checksum: string; producer_module: string; size: number;
  source: {asset_id: string; display_name: string}[];
};
export type QualityManifest = {
  manifest_id: string; logical_id: string; version: number; lifecycle: string; completeness: string; checksum: string;
  scope_key: string; root_run_id: string; workflow_snapshot_id: string; input_root: string; policy_root: string;
  lineage_root: string; quality_report_id: string;
  head: {manifest_id: string | null; revision: number; is_current: boolean} | null;
  groups: {kind: string; count: number; entries: QualityManifestEntry[]}[];
  omissions: {count: number; by_reason: Record<string, number>; items: {group_kind: string; target_id: string; reason_code: string}[]};
};
export type QualityReviewItem = {
  requirement_id: string; artifact_id: string; artifact_kind: string; semantic_key: string | null;
  decision_score_bp: number | null; support_coverage_bp: number | null; reason_codes: string[];
  evidence: {owner: string; kind: string; object_id: string}[]; asset_id: string; display_name: string | null;
  state: 'OPEN' | 'DECIDED'; action: 'APPROVE' | 'REJECT' | null; reason: string | null; actor_id: string | null;
  decided_at: string | null; effect_state: 'PENDING' | 'APPLIED' | 'FAILED' | null; receipt_state: string | null;
  result_artifact_id: string | null; version: number; processors?: string[] | null;
  unit_kind?: 'DOCUMENT' | 'RECORDS' | null; value?: unknown; value_details?: Record<string, unknown>;
};
export type QualityReviewDetail = Omit<QualityReviewItem, 'evidence'> & {
  details: Record<string, unknown>; value_details?: Record<string, unknown>;
  evidence: {owner: string; kind: string; object_id: string; support_role: string | null; text: string | null; reading_order: number | null}[];
};
export type QualityReviewPage = {
  total: number; counts: Record<string, number>; effects: Record<string, number>; items: QualityReviewItem[];
};
export async function getQualityReadiness() { return layer2Request(`${qualityBase}/readiness`) as Promise<QualityReadiness>; }
export async function startQualityReview(runIds: string[]) {
  return layer2Request(`${qualityBase}/actions/start`, {method: 'POST', headers: {'Idempotency-Key': crypto.randomUUID()}, body: JSON.stringify({run_ids: runIds})}) as Promise<{run_ids: string[]; extended: {from_run_id: string; run_id: string}[]; dispatched_steps: number; outcome: string}>;
}
export async function getQualityReports() { return layer2Request(`${qualityBase}/reports`) as Promise<{items: (QualityEvaluation & {run_id: string; root_run_id: string; mean_score_bp: number | null; document_gates: Record<string, number>})[]}>; }
export async function getM08Report(reportId: string) { return layer2Request(`${qualityBase}/reports/${encodeURIComponent(reportId)}`) as Promise<QualityReport>; }
export async function getQualityDocumentResults(reportId: string, assetId: string) {
  return layer2Request(`${qualityBase}/reports/${encodeURIComponent(reportId)}/documents/${encodeURIComponent(assetId)}`) as Promise<{asset_id: string; display_name: string; results: QualityRuleOutcome[]}>;
}
export async function getM08Manifest(manifestId: string) { return layer2Request(`${qualityBase}/manifests/${encodeURIComponent(manifestId)}`) as Promise<QualityManifest>; }
export async function getQualityReviewItems(params: {state?: 'OPEN' | 'DECIDED'; offset?: number; limit?: number}) {
  const query = new URLSearchParams({offset: String(params.offset ?? 0), limit: String(params.limit ?? 20)});
  if (params.state) query.set('state', params.state);
  return layer2Request(`${qualityBase}/review-items?${query.toString()}`) as Promise<QualityReviewPage>;
}
export async function getQualityReviewItem(requirementId: string) {
  return layer2Request(`${qualityBase}/review-items/${encodeURIComponent(requirementId)}`) as Promise<QualityReviewDetail>;
}
export async function decideQualityReviewItem(requirementId: string, action: 'APPROVE' | 'REJECT', reason: string) {
  return layer2Request(`${qualityBase}/review-items/${encodeURIComponent(requirementId)}/decision`, {method: 'POST', headers: {'X-Roles': 'REVIEWER'}, body: JSON.stringify({action, reason})}) as Promise<QualityReviewItem>;
}
