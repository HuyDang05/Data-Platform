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
  HEALTHY: 'Healthy', DEGRADED: 'Degraded', UNHEALTHY: 'Incident',
  UP: 'Up', DOWN: 'Down', COMPATIBLE: 'Compatible', INCOMPATIBLE: 'Incompatible', UNKNOWN: 'Unknown',
  AVAILABLE: 'Available', NOT_CONFIGURED: 'Not configured', NOT_MIGRATED: 'Not migrated', UNAVAILABLE: 'Unavailable',
  RUNNING: 'Running', SUCCEEDED: 'Success', FAILED: 'Failed', PARTIAL: 'Partial',
  OK: 'Healthy', PASS: 'Pass', FAIL: 'Fail', WARN: 'Warning', ERROR: 'Error', REVIEW_REQUIRED: 'Needs review', NEEDS_REVIEW: 'Needs review',
  CURRENT: 'Current', PUBLISHED: 'Published', SUPERSEDED: 'Superseded', COMPLETE: 'Complete', COMPLETED: 'Completed',
  ACTIVE: 'Active', DRAFT: 'Draft', ARCHIVED: 'Archived', DISABLED: 'Disabled', ENABLED: 'Enabled',
  QUEUED: 'Waiting', PENDING: 'Waiting', PLANNED: 'Planned', NOT_STARTED: 'Not started', NOT_RUN: 'Not run', DISPATCHED: 'Sent',
  IN_PROGRESS: 'Processing', READY: 'Ready', RETRY_WAIT: 'Retry wait', PAUSED: 'Paused', CANCELLED: 'Cancelled', SKIPPED: 'Skipped',
  BLOCKED: 'Blocked', QUARANTINED: 'Quarantined', EXPIRED: 'Expired', REVOKED: 'Revoked', STALE: 'Stale',
  APPLIED: 'Applied', APPROVED: 'Approved', REJECTED: 'Rejected', ACCEPTED: 'Accepted', OPEN: 'Open', DECIDED: 'Decided',
  ELIGIBLE: 'Eligible', OUT_OF_SCOPE: 'Out of scope', CONNECTED: 'Connected', COMMITTED: 'Recorded',
  ALLOWED: 'Allowed', DENIED: 'Rejected', ANSWERED: 'Answered', NO_MATCH: 'Not found',
  NOT_IMPLEMENTED: 'Not supported', NOT_APPLICABLE: 'Not applicable', BETA: 'Experimental', FORBIDDEN: 'Not authorized',
  MODEL_ONLY: 'Model only', CONFLICT: 'Conflict', VERIFIED: 'Verified', BROKEN: 'Broken', HEALTHY_STORE: 'Up',
};

export function statusLabel(code: string | null | undefined): string {
  if (!code) return '—';
  return STATUS_LABELS[code.toUpperCase()] ?? code;
}
