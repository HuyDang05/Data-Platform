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
  m05_total: number; m05_started: number; ready: boolean; blocking_reason: string | null;
};
export async function getEntityResolutionReadiness() {
  return layer2Request('/api/management/v1/layer2/entity-resolution/readiness') as Promise<{items: EntityResolutionReadinessItem[]; minimum_sources: number; ready_sources: number}>;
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
export async function getM04OutputPage(runId: string, artifactId: string, cursor: string | null, pageSize: number) {
  const query = new URLSearchParams({page_size: String(pageSize)});
  if (cursor) query.set('cursor', cursor);
  return m04OutputPageSchema.parse(await layer2Request(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/outputs/${encodeURIComponent(artifactId)}/normalized-outputs?${query.toString()}`));
}
export async function getM04OutputSummary(runId: string, artifactId: string) { return m04SummarySchema.parse(await layer2Request(`/api/management/v1/layer2/runs/${encodeURIComponent(runId)}/outputs/${encodeURIComponent(artifactId)}/normalized-summary`)); }
export async function getM04Observations(runId: string, assetId: string) { return normalizationObservationPageSchema.parse(await layer2Request(`/api/management/v1/layer2/normalization/observations?run_id=${encodeURIComponent(runId)}&asset_id=${encodeURIComponent(assetId)}&page_size=200`)); }
