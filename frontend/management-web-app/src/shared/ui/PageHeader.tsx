import {useEffect, useState, type ReactNode} from 'react';
import {Icon, type IconName} from './Icon';
import './ui.css';

interface PageHeaderProps {
  overline?: string;
  title: string;
  description?: ReactNode;
  /** At most one primary + two secondary buttons (P00 page header rule). */
  actions?: ReactNode;
  live?: ReactNode;
}

/** G-01 page header template: overline module code, H1, one-line description, actions, live meta. */
export function PageHeader({overline, title, description, actions, live}: PageHeaderProps) {
  return (
    <>
      <div className="dp-page-header">
        <div className="dp-page-header__text">
          {overline ? <span className="dp-overline">{overline}</span> : null}
          <h1>{title}</h1>
          {description ? <p>{description}</p> : null}
        </div>
        {actions ? <div className="dp-page-header__actions">{actions}</div> : null}
      </div>
      {live}
    </>
  );
}

interface LiveIndicatorProps {
  /** `dataUpdatedAt` of the TanStack query (ms epoch); 0 = never loaded. */
  updatedAt: number;
  paused?: boolean;
  refreshing?: boolean;
  onRefresh?: () => void;
}

/** "Trực tiếp · cập nhật N giây trước" — the age is computed from the real last fetch time. */
export function LiveIndicator({updatedAt, paused = false, refreshing = false, onRefresh}: LiveIndicatorProps) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const seconds = updatedAt > 0 ? Math.max(0, Math.round((now - updatedAt) / 1000)) : null;
  const text = paused
    ? 'Đã dừng cập nhật'
    : seconds === null
      ? 'Đang tải dữ liệu…'
      : `Trực tiếp · cập nhật ${seconds} giây trước`;
  return (
    <div className="dp-live" role="status" aria-live="polite">
      <span className="dp-live__text">
        <span aria-hidden="true" className={`dp-live__dot${paused || seconds === null ? ' dp-live__dot--paused' : ''}`} />
        {text}
      </span>
      {onRefresh ? (
        <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Làm mới" title="Làm mới" onClick={onRefresh}>
          <Icon name="refresh" size={14} className={refreshing ? 'dp-spin' : undefined} />
        </button>
      ) : null}
    </div>
  );
}

interface ScreenPlaceholderProps {
  code: string;
  title: string;
  icon?: IconName;
  description?: string;
}

/** Honest state for a route whose new screen is not built yet (never fake data). */
export function ScreenPlaceholder({code, title, icon = 'dash', description}: ScreenPlaceholderProps) {
  return (
    <div className="dp-placeholder">
      <span className="dp-placeholder__icon"><Icon name={icon} size={20} /></span>
      <h2>{title}</h2>
      <p style={{margin: 0, maxWidth: 520}}>{description ?? 'Màn hình này chưa được dựng theo thiết kế mới.'}</p>
      <code>{code}</code>
    </div>
  );
}
