import type {z} from 'zod';
import {ApiError, toApiError} from './errors';
import {identityHeaders} from './session';

export type QueryValue = string | number | boolean | null | undefined;

export interface RequestOptions<T> {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  query?: Record<string, QueryValue | readonly string[]>;
  body?: unknown;
  /** Zod schema of the success body (use loose objects for large projections). */
  schema: z.ZodType<T>;
  /** Narrow `X-Roles` for this call (e.g. DATA_STEWARD for candidate decisions). */
  roles?: readonly string[];
  /** Send an `Idempotency-Key` (generated unless `idempotencyKey` is given). */
  idempotent?: boolean;
  idempotencyKey?: string;
  /** Statuses whose body is still a valid `schema` payload (e.g. 503 from GET /health). */
  acceptStatuses?: readonly number[];
  /** Skip identity headers (public foundation routes such as /health). */
  anonymous?: boolean;
  signal?: AbortSignal;
}

export interface ApiResult<T> {
  data: T;
  status: number;
  /** `X-Correlation-ID` of the response (or the one this client sent). */
  correlationId: string | null;
}

function newId(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(16)}-${Math.random().toString(16).slice(2)}`;
}

export function buildUrl(path: string, query?: RequestOptions<unknown>['query']): string {
  if (!query) return path;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === undefined || value === null || value === '') continue;
    if (Array.isArray(value)) {
      if (value.length > 0) params.set(key, value.join(','));
    } else {
      params.set(key, String(value));
    }
  }
  const text = params.toString();
  return text ? `${path}?${text}` : path;
}

/**
 * The only HTTP entry point of the new UI: identity headers from the session, a fresh
 * correlation id per request, optional idempotency key, Zod-validated success bodies and a
 * single `ApiError` for every failure (network, envelope, contract drift).
 */
export async function apiRequest<T>(path: string, options: RequestOptions<T>): Promise<ApiResult<T>> {
  const correlationId = newId();
  const headers = new Headers({Accept: 'application/json', 'X-Correlation-ID': correlationId});
  if (!options.anonymous) {
    Object.entries(identityHeaders(options.roles)).forEach(([key, value]) => headers.set(key, value));
  }
  if (options.idempotent || options.idempotencyKey) {
    headers.set('Idempotency-Key', options.idempotencyKey ?? newId());
  }
  if (options.body !== undefined) headers.set('Content-Type', 'application/json');

  let response: Response;
  try {
    response = await globalThis.fetch(buildUrl(path, options.query), {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError('Cannot reach the Management API.', null, 'NETWORK_UNREACHABLE', correlationId, true);
  }
  const responseCorrelation = response.headers.get('X-Correlation-ID') ?? correlationId;
  const body: unknown = response.status === 204 ? null : await response.json().catch(() => undefined);
  const accepted = response.ok || (options.acceptStatuses?.includes(response.status) ?? false);
  if (!accepted) throw toApiError(body, response.status, responseCorrelation);
  const parsed = options.schema.safeParse(body);
  if (!parsed.success) {
    throw new ApiError(
      `Response does not match the contract (${path}).`,
      response.status,
      'CONTRACT_MISMATCH',
      responseCorrelation,
      false,
      'contract',
    );
  }
  return {data: parsed.data, status: response.status, correlationId: responseCorrelation};
}

/** Body only, for TanStack Query `queryFn`. */
export async function apiGet<T>(path: string, options: Omit<RequestOptions<T>, 'method' | 'body'>): Promise<T> {
  return (await apiRequest(path, {...options, method: 'GET'})).data;
}
