/** P00 §6 — one mapping from backend state codes to the six badge variants. */

export type StatusVariant = 'success' | 'running' | 'pending' | 'warning' | 'danger' | 'review' | 'neutral';

const VARIANTS: Record<Exclude<StatusVariant, 'pending'> | 'pending', readonly string[]> = {
  success: ['SUCCEEDED', 'AVAILABLE', 'UP', 'PASS', 'VERIFIED', 'ACTIVE', 'CURRENT', 'ELIGIBLE', 'APPROVED', 'COMPLETE', 'COMPLETED', 'HEALTHY', 'APPLIED', 'ANSWERED', 'COMPATIBLE', 'CONNECTED', 'READY_STORE'],
  running: ['RUNNING', 'DISPATCHED', 'READY', 'BUILDING', 'ACCEPTED', 'IN_PROGRESS'],
  pending: ['QUEUED', 'PLANNED', 'PENDING', 'WAITING_FOR_START', 'NOT_STARTED'],
  warning: ['RETRY_WAIT', 'PARTIAL', 'DEGRADED', 'BETA', 'NOT_MIGRATED', 'WARN', 'PAUSED', 'EXPIRED', 'STALE', 'UNKNOWN', 'IN_PROCESS_RING'],
  danger: ['FAILED', 'DOWN', 'FAIL', 'ERROR', 'QUARANTINED', 'BLOCKED', 'REJECTED', 'BROKEN', 'REVOKED', 'UNHEALTHY', 'DENIED', 'INCOMPATIBLE', 'UNAVAILABLE'],
  review: ['REVIEW_REQUIRED', 'NEEDS_REVIEW', 'PENDING_APPROVAL', 'OPEN', 'MODEL_ONLY', 'CONFLICT'],
  neutral: ['NOT_CONFIGURED', 'DISABLED', 'NOT_IMPLEMENTED', 'NOT_RUN', 'SKIPPED', 'CANCELLED', 'OUT_OF_SCOPE', 'NOT_APPLICABLE', 'ARCHIVED', 'SUPERSEDED', 'DRAFT', 'NOT_EXPOSED', 'NOT_OBSERVED', 'NOT_REGISTERED'],
};

const INDEX = new Map<string, StatusVariant>();
(Object.entries(VARIANTS) as [StatusVariant, readonly string[]][]).forEach(([variant, codes]) => codes.forEach(code => INDEX.set(code, variant)));

export function statusVariant(code: string | null | undefined): StatusVariant {
  if (!code) return 'neutral';
  const normalized = code.toUpperCase();
  if (INDEX.has(normalized)) return INDEX.get(normalized)!;
  if (normalized.startsWith('WAITING_FOR_')) return 'warning';
  return 'neutral';
}

/** Vietnamese labels for codes the shell shows; screens extend this in shared/i18n. */
export const STATUS_LABELS: Record<string, string> = {
  HEALTHY: 'Ổn định', DEGRADED: 'Suy giảm', UNHEALTHY: 'Sự cố',
  UP: 'Hoạt động', DOWN: 'Ngừng', COMPATIBLE: 'Tương thích', INCOMPATIBLE: 'Không tương thích', UNKNOWN: 'Không rõ',
  AVAILABLE: 'Khả dụng', NOT_CONFIGURED: 'Chưa cấu hình', NOT_MIGRATED: 'Chưa migrate', UNAVAILABLE: 'Không khả dụng',
  RUNNING: 'Đang chạy', SUCCEEDED: 'Thành công', FAILED: 'Thất bại', PARTIAL: 'Một phần',
};

export function statusLabel(code: string | null | undefined): string {
  if (!code) return '—';
  return STATUS_LABELS[code.toUpperCase()] ?? code;
}
