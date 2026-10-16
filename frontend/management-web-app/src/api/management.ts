import createClient from 'openapi-fetch';
import {z} from 'zod';
import type {paths} from './generated/schema';
import {connectorPageSchema, connectorSchema, dashboardSchema} from '../features/management/model';
import {runSchema, sourcePageSchema, sourceSchema, type SourceCreateRequest} from '../features/sources/model';

const client = createClient<paths>({
  baseUrl: globalThis.location?.origin ?? 'http://localhost',
  fetch: (...args) => globalThis.fetch(...args),
});

const problemSchema = z.object({
  title: z.string().optional(),
  detail: z.string().nullable().optional(),
  status: z.number().optional(),
  code: z.string().optional(),
  correlation_id: z.string().optional(),
}).passthrough();

export class ManagementApiError extends Error {
  constructor(
    message: string,
    readonly code = 'MANAGEMENT_REQUEST_FAILED',
    readonly correlationId?: string,
  ) {
    super(message);
    this.name = 'ManagementApiError';
  }
}

function toApiError(error: unknown) {
  const parsed = problemSchema.safeParse(error);
  if (!parsed.success) return new ManagementApiError('Không thể đọc dữ liệu quản trị lúc này.');
  const detail = parsed.data.detail || parsed.data.title || 'Yêu cầu quản trị không thành công.';
  return new ManagementApiError(detail, parsed.data.code, parsed.data.correlation_id);
}

export async function getDashboard() {
  const {data, error} = await client.GET('/api/management/v1/dashboard');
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

const actorHeaders = {'X-Organization-ID': 'thesis-org', 'X-Principal-ID': 'operator', 'X-Roles': 'PLATFORM_ADMIN'};

export async function getSources() {
  const {data, error} = await client.GET('/api/management/v1/sources', {params: {header: actorHeaders}});
  if (error || !data) throw toApiError(error);
  return sourcePageSchema.parse(data);
}

export async function getSource(sourceId: string) {
  const {data, error} = await client.GET('/api/management/v1/sources/{source_id}', {params: {path: {source_id: sourceId}}});
  if (error || !data) throw toApiError(error);
  return sourceSchema.parse(data);
}

export async function createSource(body: SourceCreateRequest) {
  const {data, error} = await client.POST('/api/management/v1/sources', {params: {header: {'Idempotency-Key': crypto.randomUUID()}}, body});
  if (error || !data) throw toApiError(error);
  return sourceSchema.parse(data);
}

export async function requestRun(sourceId: string, kind: 'validate' | 'discover') {
  const path = kind === 'validate' ? '/api/management/v1/sources/{source_id}/actions/validate' : '/api/management/v1/sources/{source_id}/actions/discover';
  const request = kind === 'validate' ? client.POST(path, {params: {path: {source_id: sourceId}, header: {'Idempotency-Key': crypto.randomUUID()}}}) : client.POST(path, {params: {path: {source_id: sourceId}, header: {'Idempotency-Key': crypto.randomUUID()}}});
  const {data, error} = await request;
  if (error || !data) throw toApiError(error);
  return runSchema.parse(data);
}

export async function getRun(runId: string) {
  const {data, error} = await client.GET('/api/management/v1/runs/{run_id}', {params: {path: {run_id: runId}}});
  if (error || !data) throw toApiError(error);
  return runSchema.parse(data);
}
