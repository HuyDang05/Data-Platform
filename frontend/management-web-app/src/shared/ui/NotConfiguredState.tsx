import {Icon} from './Icon';
import './ui.css';

/** Compact P00 NotConfiguredState: dashed border, plug icon, reason code (not an error). */
export function NotConfiguredState({title = 'Chưa cấu hình trong tiến trình hiện tại', code, hint}: {title?: string; code?: string; hint?: string}) {
  return (
    <div className="dp-notconfigured" role="status">
      <Icon name="plug" size={14} style={{marginTop: 1}} />
      <span style={{minWidth: 0}}>
        <strong>{title}</strong>
        {hint ? <span>{hint} </span> : null}
        {code ? <code>{code}</code> : null}
      </span>
    </div>
  );
}
