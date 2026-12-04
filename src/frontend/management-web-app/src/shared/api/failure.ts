import {isApiError} from './errors';

/** How one card should render a failed source: not configured / forbidden / generic error. */
export type CardFailure = {kind: 'not-configured' | 'forbidden' | 'error'; code: string} | null;

export function failureOf(error: unknown): CardFailure {
  if (!error) return null;
  if (!isApiError(error)) return {kind: 'error', code: 'UNKNOWN_ERROR'};
  if (error.kind === 'not-configured') return {kind: 'not-configured', code: error.code};
  if (error.kind === 'forbidden') return {kind: 'forbidden', code: error.code};
  return {kind: 'error', code: error.code};
}

/** Vietnamese explanation of a rejected operator command (run control, Layer 3 resync…). */
export function describeCommandFailure(code: string, status: number | null): string {
  if (status === 403 || code === 'MANAGEMENT_FORBIDDEN') return 'The current session lacks the OPERATOR role.';
  if (status === 404) return 'Run not found — its lineage may have been deleted.';
  if (status === 409) return 'The run changed state; reload the list and retry.';
  return `Backend rejected the command (${code}${status ? ` · HTTP ${status}` : ''}).`;
}
