import {statusLabel, statusVariant, type StatusVariant} from '../status/statusMap';
import './ui.css';

interface StatusBadgeProps {
  /** Backend code (SUCCEEDED, NOT_CONFIGURED…); drives the variant and the hover title. */
  code: string | null | undefined;
  /** Vietnamese label; defaults to the shared label of the code. */
  label?: string;
  variant?: StatusVariant;
  size?: 'sm' | 'md';
}

/** P00 StatusBadge: dot shape + label (never colour alone); NOT_CONFIGURED gets a dashed border. */
export function StatusBadge({code, label, variant, size = 'md'}: StatusBadgeProps) {
  const resolved = variant ?? statusVariant(code);
  const dashed = (code ?? '').toUpperCase() === 'NOT_CONFIGURED';
  return (
    <span
      className={`dp-badge dp-badge--${resolved === 'pending' ? 'neutral' : resolved} dp-badge--${size}${dashed ? ' dp-badge--dashed' : ''}`}
      title={code ?? undefined}
    >
      <span aria-hidden="true" className={`dp-badge__dot dp-badge__dot--${resolved}`} />
      {label ?? statusLabel(code)}
    </span>
  );
}
