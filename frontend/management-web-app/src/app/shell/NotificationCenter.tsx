import {useState} from 'react';
import {Link} from 'react-router-dom';
import {Icon} from '../../shared/ui/Icon';
import type {ShellNotification} from './useShellData';

type Tab = 'all' | 'act' | 'sys';

const relative = new Intl.RelativeTimeFormat('vi-VN', {numeric: 'auto'});
const absolute = new Intl.DateTimeFormat('vi-VN', {day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZone: 'Asia/Ho_Chi_Minh'});

function ago(timestamp: number, now: number): string {
  const seconds = Math.round((timestamp - now) / 1000);
  if (Math.abs(seconds) < 60) return relative.format(seconds, 'second');
  const minutes = Math.round(seconds / 60);
  if (Math.abs(minutes) < 60) return relative.format(minutes, 'minute');
  const hours = Math.round(minutes / 60);
  if (Math.abs(hours) < 24) return relative.format(hours, 'hour');
  return relative.format(Math.round(hours / 24), 'day');
}

function sameDay(left: number, right: number) {
  const key = (value: number) => new Date(value).toLocaleDateString('vi-VN', {timeZone: 'Asia/Ho_Chi_Minh'});
  return key(left) === key(right);
}

interface NotificationCenterProps {
  items: ShellNotification[];
  firstSeen: Record<string, number>;
  read: Record<string, number>;
  onMarkAll: () => void;
  onClose: () => void;
}

/** Aggregated client-side from live status (no alert store / push exists — README §11 #8). */
export function NotificationCenter({items, firstSeen, read, onMarkAll, onClose}: NotificationCenterProps) {
  const [tab, setTab] = useState<Tab>('all');
  // Opening the drawer mounts it: relative times are computed against that moment.
  const [now] = useState(() => Date.now());
  const visible = items
    .filter(item => tab === 'all' || (tab === 'act' ? item.actionable : item.system))
    .sort((left, right) => (firstSeen[right.id] ?? now) - (firstSeen[left.id] ?? now));
  const groups = [
    {title: 'Hôm nay', items: visible.filter(item => sameDay(firstSeen[item.id] ?? now, now))},
    {title: 'Trước đó', items: visible.filter(item => !sameDay(firstSeen[item.id] ?? now, now))},
  ].filter(group => group.items.length > 0);
  const tabs: [Tab, string, number][] = [
    ['all', 'Tất cả', items.length],
    ['act', 'Cần xử lý', items.filter(item => item.actionable).length],
    ['sys', 'Hệ thống', items.filter(item => item.system).length],
  ];
  const unread = items.some(item => !read[item.id]);

  return (
    <div className="dp-modal-layer dp-modal-layer--drawer" onClick={onClose}>
      <aside className="dp-notif" role="dialog" aria-modal="true" aria-label="Trung tâm thông báo" onClick={event => event.stopPropagation()}>
        <div className="dp-notif__head">
          <h2>Thông báo</h2>
          <button type="button" className="dp-text-btn dp-focus" onClick={onMarkAll} disabled={!unread}><Icon name="checkAll" size={14} />Đánh dấu đã đọc tất cả</button>
          <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Đóng" onClick={onClose}><Icon name="x" /></button>
        </div>
        <div className="dp-tabs" role="tablist">
          {tabs.map(([key, label, count]) => (
            <button key={key} type="button" role="tab" aria-selected={tab === key} className="dp-tab dp-focus" onClick={() => setTab(key)}>
              {label}<span className="dp-tab__count">{count}</span>
            </button>
          ))}
        </div>
        <div className="dp-notif__list">
          {groups.map(group => (
            <div className="dp-notif__group" key={group.title}>
              <div className="dp-notif__group-title">{group.title}</div>
              {group.items.map(item => {
                const seen = firstSeen[item.id] ?? now;
                const isUnread = !read[item.id];
                return (
                  <div key={item.id} className={`dp-notif__item${isUnread ? ' dp-notif__item--unread' : ''}`}>
                    <span className={`dp-notif__icon dp-tone-${item.variant}`}><Icon name={item.icon} size={15} /></span>
                    <div className="dp-notif__body">
                      <strong>{item.title}</strong>
                      <span className="dp-notif__detail" title={item.detail}>{item.detail}</span>
                      <span className="dp-notif__meta">
                        <time dateTime={new Date(seen).toISOString()} title={`Lần đầu thấy: ${absolute.format(seen)}`}>{ago(seen, now)}</time>
                        <span aria-hidden="true">·</span>
                        <Link to={item.link} onClick={onClose}>{item.linkLabel}</Link>
                      </span>
                    </div>
                    {isUnread ? <span className="dp-notif__unread" title="Chưa đọc" /> : null}
                  </div>
                );
              })}
            </div>
          ))}
          {visible.length === 0 ? <div className="dp-notif__empty">Không có thông báo trong mục này</div> : null}
        </div>
        <div className="dp-notif__foot">Thông báo được tổng hợp từ trạng thái hệ thống mỗi 10–30 giây</div>
      </aside>
    </div>
  );
}
