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
  if (status === 403 || code === 'MANAGEMENT_FORBIDDEN') return 'Phiên hiện tại không có quyền OPERATOR.';
  if (status === 404) return 'Không tìm thấy run — có thể lineage đã bị xóa.';
  if (status === 409) return 'Run đã thay đổi trạng thái; tải lại danh sách rồi thử lại.';
  return `Backend từ chối lệnh (${code}${status ? ` · HTTP ${status}` : ''}).`;
}
