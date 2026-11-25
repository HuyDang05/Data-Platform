import {useCallback, useEffect, useState} from 'react';
import {Link, Outlet, useLocation, useNavigate} from 'react-router-dom';
import {useSession} from '../../shared/api/SessionProvider';
import {useTheme} from '../../shared/theme/ThemeProvider';
import {Icon} from '../../shared/ui/Icon';
import {StatusBadge} from '../../shared/ui/StatusBadge';
import {CommandPalette} from './CommandPalette';
import {NAV_GROUPS, routeContext, type NavItem} from './navigation';
import {NotificationCenter} from './NotificationCenter';
import {focusPageFilter, shortcutAction} from './shortcuts';
import {useReadNotifications, useShellData, type HealthLevel, type NavBadge} from './useShellData';
import './shell.css';
import '../../shared/ui/ui.css';

const COLLAPSE_KEY = 'dp.control-plane.sidebar-collapsed.v1';
const DRAWER_QUERY = '(max-width: 1100px)';

const LEVEL: Record<HealthLevel, {label: string; tone: string}> = {
  healthy: {label: 'Ổn định', tone: 'success'},
  degraded: {label: 'Suy giảm', tone: 'warning'},
  unhealthy: {label: 'Sự cố', tone: 'danger'},
  offline: {label: 'Mất kết nối', tone: 'danger'},
  loading: {label: 'Đang kiểm tra', tone: 'neutral'},
};

function readCollapsed() {
  try {
    return globalThis.localStorage?.getItem(COLLAPSE_KEY) === '1';
  } catch {
    return false;
  }
}

function useDrawerMode() {
  const [drawer, setDrawer] = useState(() => globalThis.matchMedia?.(DRAWER_QUERY).matches ?? false);
  useEffect(() => {
    const query = globalThis.matchMedia?.(DRAWER_QUERY);
    if (!query) return undefined;
    const update = () => setDrawer(query.matches);
    query.addEventListener?.('change', update);
    return () => query.removeEventListener?.('change', update);
  }, []);
  return drawer;
}

function formatTime(iso: string | undefined) {
  if (!iso) return '—';
  return new Intl.DateTimeFormat('vi-VN', {hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZone: 'Asia/Ho_Chi_Minh'}).format(new Date(iso));
}

function initials(principal: string) {
  const letters = principal.replace(/[^A-Za-z0-9]/g, '');
  return (letters.slice(0, 2) || '??').toUpperCase();
}

type Overlay = 'none' | 'status' | 'palette' | 'notif';

export function AppShell() {
  const location = useLocation();
  const {session} = useSession();
  const {resolved, toggle} = useTheme();
  const shell = useShellData();
  const {read, markAll} = useReadNotifications();
  const drawerMode = useDrawerMode();
  const [collapsedPref, setCollapsedPref] = useState(readCollapsed);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [overlay, setOverlay] = useState<Overlay>('none');
  const [tip, setTip] = useState<{label: string; top: number} | null>(null);
  const collapsed = !drawerMode && collapsedPref;
  const context = routeContext(location.pathname);
  const unread = shell.notifications.filter(item => !read[item.id]).length;
  const level = LEVEL[shell.level];

  // Close overlays when the route changes (state adjusted during render, not in an effect).
  const [shownPath, setShownPath] = useState(location.pathname);
  if (shownPath !== location.pathname) {
    setShownPath(location.pathname);
    setDrawerOpen(false);
    setOverlay('none');
  }

  const navigate = useNavigate();
  useEffect(() => {
    let gArmedUntil = 0;
    const onKey = (event: KeyboardEvent) => {
      const action = shortcutAction(event, Date.now() < gArmedUntil);
      gArmedUntil = 0;
      if (!action) return;
      if (action.kind === 'palette') {
        event.preventDefault();
        setOverlay(current => (current === 'palette' ? 'none' : 'palette'));
      } else if (action.kind === 'escape') {
        setOverlay('none');
        setDrawerOpen(false);
      } else if (action.kind === 'arm-g') {
        gArmedUntil = Date.now() + 1200;
      } else if (action.kind === 'focus-filter') {
        if (focusPageFilter()) event.preventDefault();
      } else {
        event.preventDefault();
        void navigate(action.to);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [navigate]);

  const toggleCollapse = () => {
    const next = !collapsedPref;
    setCollapsedPref(next);
    setTip(null);
    try {
      globalThis.localStorage?.setItem(COLLAPSE_KEY, next ? '1' : '0');
    } catch {
      // Storage blocked: keep the choice for this tab only.
    }
  };

  const showTip = useCallback((event: {currentTarget: HTMLElement}, label: string) => {
    if (!collapsed) return;
    const rect = event.currentTarget.getBoundingClientRect();
    setTip({label, top: rect.top + 2});
  }, [collapsed]);

  const sidebarClass = ['dp-sidebar', collapsed && 'dp-sidebar--collapsed', drawerMode && 'dp-sidebar--drawer', drawerMode && drawerOpen && 'dp-sidebar--open'].filter(Boolean).join(' ');
  const version = shell.health
    ? `v${shell.health.application.application_version} · ${shell.health.application.source_revision.slice(0, 7)}`
    : 'phiên bản —';
  const environment = import.meta.env.MODE;

  return (
    <div className={`dp-shell${drawerMode ? ' dp-shell--drawer' : ''}`}>
      <aside className={sidebarClass} aria-label="Điều hướng chính">
        <div className="dp-sidebar__head">
          <span className="dp-logo"><Icon name="logo" /></span>
          {!collapsed ? <span className="dp-brand"><strong>Data Platform</strong><span>Control Plane</span></span> : null}
          {drawerMode ? <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label="Đóng menu" onClick={() => setDrawerOpen(false)}><Icon name="x" /></button> : null}
        </div>
        <div className="dp-org">
          <Link to="/settings" aria-label={`Tổ chức: ${session.organizationId}`} title={session.organizationId}>
            <Icon name="building" style={{color: 'var(--color-text-secondary)'}} />
            {!collapsed ? <><span className="dp-org__name">{session.organizationId}</span><Icon name="chevUD" size={14} style={{color: 'var(--color-text-tertiary)'}} /></> : null}
          </Link>
        </div>
        <nav className="dp-nav" aria-label="Menu">
          {NAV_GROUPS.map((group, index) => (
            <div className="dp-nav__group" key={group.title}>
              {!collapsed ? <div className="dp-nav__head"><span>{group.title}</span><span>{group.code}</span></div> : null}
              {collapsed && index > 0 ? <div className="dp-nav__rule" /> : null}
              {group.items.map(item => (
                <SidebarItem
                  key={item.key}
                  item={item}
                  active={context.item?.key === item.key}
                  collapsed={collapsed}
                  badge={item.badge ? shell.badges[item.badge] : undefined}
                  onEnter={showTip}
                  onLeave={() => setTip(null)}
                />
              ))}
            </div>
          ))}
        </nav>
        <div className="dp-sidebar__foot">
          {!collapsed ? (
            <div className="dp-sidebar__meta">
              <span className="dp-env" title="Chế độ build của giao diện">{environment}</span>
              <span className="dp-version" title={shell.health?.application.source_revision}>{version}</span>
            </div>
          ) : <span className="dp-env dp-env--short" title={`Môi trường: ${environment}`}>{environment.slice(0, 3)}</span>}
          {!drawerMode ? (
            <button type="button" className="dp-icon-btn dp-icon-btn--sm" aria-label={collapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'} title={collapsed ? 'Mở rộng thanh bên' : 'Thu gọn thanh bên'} onClick={toggleCollapse}>
              <Icon name={collapsed ? 'chevR' : 'chevL'} />
            </button>
          ) : null}
        </div>
      </aside>

      <div className="dp-main">
        <header className="dp-topbar">
          {drawerMode ? <button type="button" className="dp-menu-btn dp-focus" aria-label="Mở menu" onClick={() => setDrawerOpen(true)}><Icon name="menu" /></button> : null}
          <nav className="dp-breadcrumb" aria-label="Breadcrumb">
            {context.crumbs.map((crumb, index) => {
              const last = index === context.crumbs.length - 1;
              const className = [last && 'dp-crumb--last', crumb.mono && 'dp-crumb--mono'].filter(Boolean).join(' ') || undefined;
              return (
                <span key={`${crumb.label}-${index}`} style={{display: 'contents'}}>
                  {index > 0 ? <Icon name="chevRight" size={12} /> : null}
                  {crumb.path && !last ? <Link to={crumb.path}>{crumb.label}</Link> : <span className={className} aria-current={last ? 'page' : undefined}>{crumb.label}</span>}
                </span>
              );
            })}
          </nav>
          <button type="button" className="dp-search dp-focus" aria-label="Tìm kiếm — mở Command Palette" onClick={() => setOverlay('palette')}>
            <Icon name="search" size={14} />
            <span>Tìm trang, run, manifest, correlation ID…</span>
            <kbd className="dp-kbd">⌘K</kbd>
          </button>
          <div className="dp-topbar__right">
            <div style={{position: 'relative'}}>
              <button
                type="button"
                className={`dp-status-pill dp-focus dp-tone-${level.tone}`}
                aria-haspopup="dialog"
                aria-expanded={overlay === 'status'}
                aria-label={`Trạng thái hệ thống: ${level.label}`}
                title="Trạng thái hệ thống"
                onClick={() => setOverlay(current => (current === 'status' ? 'none' : 'status'))}
              >
                <span aria-hidden="true" className={`dp-status-dot dp-status-dot--${shell.level}`} />
                {level.label}
                <Icon name="chevDown" size={12} strokeWidth={2.2} />
              </button>
              {overlay === 'status' ? (
                <div className="dp-popover" role="dialog" aria-label="Trạng thái hệ thống">
                  <div className="dp-popover__head">
                    <div className="dp-popover__title">
                      <strong>Quan sát lúc {formatTime(shell.health?.observed_at)}</strong>
                      <span>Trạng thái hệ thống · tự làm mới mỗi 10 giây</span>
                    </div>
                    <span className={`dp-badge dp-badge--md dp-tone-${level.tone}`}><span aria-hidden="true" className={`dp-status-dot dp-status-dot--${shell.level}`} style={{width: 6, height: 6}} />{level.label}</span>
                  </div>
                  <div className="dp-popover__rows">
                    {shell.rows.map(row => (
                      <div className="dp-health-row" key={row.key}>
                        <Icon name={row.icon} />
                        <div className="dp-health-row__body">
                          <span className="dp-health-row__name">{row.name}{row.ms ? <span>{row.ms}</span> : null}</span>
                          {row.sub ? <span className="dp-health-row__sub">{row.sub}</span> : null}
                        </div>
                        <StatusBadge code={row.code} label={row.label} size="sm" />
                      </div>
                    ))}
                  </div>
                  <div className="dp-popover__foot">
                    <p>Health API không kiểm tra worker (<code>worker_execution_checked = false</code>).</p>
                    <Link className="dp-link-arrow" to="/monitoring/health">Mở trang Sức khỏe hệ thống<Icon name="arrow" size={14} /></Link>
                  </div>
                </div>
              ) : null}
            </div>
            <button type="button" className="dp-icon-btn" style={{position: 'relative'}} aria-label={`Thông báo${unread ? ` — ${unread} chưa đọc` : ''}`} onClick={() => setOverlay('notif')}>
              <Icon name="bell" size={18} />
              {unread ? <span className="dp-bell-count">{unread}</span> : null}
            </button>
            <button type="button" className="dp-icon-btn" aria-label="Chuyển giao diện Light/Dark" title="Light / Dark" onClick={toggle}>
              <Icon name={resolved === 'dark' ? 'sun' : 'moon'} size={18} />
            </button>
            <div className="dp-divider" />
            <Link className="dp-account dp-focus" to="/settings" aria-label={`Tài khoản ${session.principalId}`}>
              <span className="dp-avatar">{initials(session.principalId)}</span>
              <span className="dp-account__text">
                <strong>{session.principalId}</strong>
                <span className="dp-role-chip" title={session.roles.join(', ')}>{session.roles[0]}{session.roles.length > 1 ? ` +${session.roles.length - 1}` : ''}</span>
              </span>
            </Link>
          </div>
        </header>
        <main className="dp-content" id="main-content">
          <div className="dp-content__inner">
            {shell.healthError?.kind === 'network' ? (
              <div className="dp-banner dp-tone-danger" role="alert">
                <Icon name="alert" />
                <span>Không kết nối được Management API — đang thử lại mỗi 10 giây.</span>
                {shell.healthError.correlationId ? <code>{shell.healthError.correlationId}</code> : null}
              </div>
            ) : null}
            <Outlet />
          </div>
        </main>
      </div>

      {collapsed && tip ? <div className="dp-tooltip" role="tooltip" style={{left: 72, top: tip.top}}>{tip.label}</div> : null}
      {drawerMode && drawerOpen ? <div className="dp-backdrop" onClick={() => setDrawerOpen(false)} /> : null}
      {overlay === 'status' ? <div className="dp-click-catcher" onClick={() => setOverlay('none')} /> : null}
      {overlay === 'palette' ? <CommandPalette onClose={() => setOverlay('none')} /> : null}
      {overlay === 'notif' ? (
        <NotificationCenter
          items={shell.notifications}
          firstSeen={shell.firstSeen}
          read={read}
          onMarkAll={() => markAll(shell.notifications.map(item => item.id))}
          onClose={() => setOverlay('none')}
        />
      ) : null}
    </div>
  );
}

interface SidebarItemProps {
  item: NavItem;
  active: boolean;
  collapsed: boolean;
  badge?: NavBadge;
  onEnter: (event: {currentTarget: HTMLElement}, label: string) => void;
  onLeave: () => void;
}

function SidebarItem({item, active, collapsed, badge, onEnter, onLeave}: SidebarItemProps) {
  return (
    // Active state comes from routeContext (detail routes map to their parent item).
    <Link
      to={item.path}
      className={`dp-nav__item${active ? ' active' : ''}`}
      aria-current={active ? 'page' : undefined}
      aria-label={badge ? `${item.label} (${badge.text})` : item.label}
      onMouseEnter={event => onEnter(event, item.label)}
      onMouseLeave={onLeave}
      onFocus={event => onEnter(event, item.label)}
      onBlur={onLeave}
    >
      <Icon name={item.icon} />
      {!collapsed ? (
        <>
          <span className="dp-nav__label">{item.label}</span>
          {badge ? <span className={`dp-nav__badge dp-tone-${badge.variant}`}>{badge.pulse ? <span className="dp-pulse-dot" /> : null}{badge.text}</span> : null}
        </>
      ) : badge ? <span aria-hidden="true" className={`dp-nav__dot dp-dot-${badge.variant}${badge.pulse ? ' dp-pulse' : ''}`} /> : null}
    </Link>
  );
}
