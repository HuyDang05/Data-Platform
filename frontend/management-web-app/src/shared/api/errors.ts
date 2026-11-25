import {z} from 'zod';

/**
 * One error model for every backend envelope the Control Plane receives:
 * - gateway problem+json: `{type, title, status, code, detail, correlation_id}`;
 * - Layer 4 / foundation envelope: `{code, message, retryable, correlation_id, ...}`;
 * - FastAPI validation: `{detail: [{loc, msg, type}]}` (422).
 */

export type ApiErrorKind =
  | 'not-configured'
  | 'unauthorized'
  | 'forbidden'
  | 'not-found'
  | 'conflict'
  | 'invalid'
  | 'rate-limited'
  | 'timeout'
  | 'unavailable'
  | 'network'
  | 'contract'
  | 'unknown';

/**
 * "This process is not configured for it" — render NotConfiguredState for the card only.
 * Codes come from the gateway (`GatewayUnavailable(..., 503)`) and the Layer 4 bridge.
 */
export const NOT_CONFIGURED_CODES = new Set([
  'LAYER2_RUNTIME_UNAVAILABLE',
  'LAYER3_M04_UNAVAILABLE',
  'LAYER3_LINEAGE_UNAVAILABLE',
  'L2_PUBLICATION_RUNTIME_UNAVAILABLE',
  'L2_M04_POLICY_REGISTRY_UNAVAILABLE',
  'L2_M04_OUTPUT_READER_UNAVAILABLE',
  'L2_M05_RUNTIME_UNAVAILABLE',
  'L2_M07_RUNTIME_UNAVAILABLE',
  'L2-M06-NOT-CONFIGURED',
  'L2-M08-NOT-CONFIGURED',
  'L4_RUNTIME_UNAVAILABLE',
  'L4_RUNTIME_DISABLED',
  'L4_M08_POLICY_UNAVAILABLE',
  'MANAGEMENT_NOT_COMPOSED',
  'MANAGEMENT_DEPENDENCY_UNAVAILABLE',
]);

/** Work in progress on the server (e.g. the M05 explorer index): retry, do not alarm. */
export const PENDING_CODES = new Set(['L2_M05_EXPLORER_BUILDING']);

const envelopeSchema = z.looseObject({
  code: z.string().optional(),
  title: z.string().optional(),
  message: z.string().optional(),
  detail: z.unknown().optional(),
  status: z.number().optional(),
  retryable: z.boolean().optional(),
  correlation_id: z.string().optional(),
});

export class ApiError extends Error {
  readonly kind: ApiErrorKind;

  constructor(
    message: string,
    readonly status: number | null,
    readonly code: string,
    readonly correlationId: string | null,
    readonly retryable = false,
    kind?: ApiErrorKind,
  ) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind ?? classify(status, code);
  }

  get pending(): boolean {
    return PENDING_CODES.has(this.code);
  }
}

export function classify(status: number | null, code: string): ApiErrorKind {
  if (NOT_CONFIGURED_CODES.has(code)) return 'not-configured';
  if (status === null) return 'network';
  if (status === 401) return 'unauthorized';
  if (status === 403) return 'forbidden';
  if (status === 404) return 'not-found';
  if (status === 409) return 'conflict';
  if (status === 400 || status === 422) return 'invalid';
  if (status === 429) return 'rate-limited';
  if (status === 504) return 'timeout';
  if (status === 503 || status === 502) return 'unavailable';
  return 'unknown';
}

function validationMessage(detail: unknown[]): string {
  return detail.map(item => {
    if (!item || typeof item !== 'object') return String(item);
    const issue = item as {loc?: unknown[]; msg?: unknown};
    const location = Array.isArray(issue.loc) ? issue.loc.join('.') : '';
    return `${location ? `${location}: ` : ''}${String(issue.msg ?? 'Yêu cầu không hợp lệ')}`;
  }).join('; ');
}

export function toApiError(body: unknown, status: number | null, fallbackCorrelation: string | null): ApiError {
  const parsed = envelopeSchema.safeParse(body);
  if (!parsed.success) {
    return new ApiError('Không đọc được phản hồi lỗi từ máy chủ.', status, 'MANAGEMENT_REQUEST_FAILED', fallbackCorrelation);
  }
  const value = parsed.data;
  const message = typeof value.detail === 'string'
    ? value.detail
    : Array.isArray(value.detail)
      ? validationMessage(value.detail)
      : value.message ?? value.title ?? 'Yêu cầu quản trị không thành công.';
  const code = value.code ?? (status === 422 ? 'REQUEST_VALIDATION_FAILED' : 'MANAGEMENT_REQUEST_FAILED');
  return new ApiError(message, status ?? value.status ?? null, code, value.correlation_id ?? fallbackCorrelation, value.retryable ?? false);
}

export function isApiError(error: unknown): error is ApiError {
  return error instanceof ApiError;
}
