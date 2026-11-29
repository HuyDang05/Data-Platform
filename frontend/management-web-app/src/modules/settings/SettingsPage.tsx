import {useQuery} from '@tanstack/react-query';
import {useState, type ReactNode} from 'react';
import {COMMAND_ROLES, hasAnyRole, healthChecks, MANAGEMENT_ROLES} from '../../shared/api';
import {queries} from '../../shared/api/queries';
import {useSession} from '../../shared/api/SessionProvider';
import {
  DEFAULT_PREFERENCES, getPreferences, INTERVAL_OPTIONS, setPreferences, type Density, type UiPreferences,
} from '../../shared/preferences/preferences';
import {useTheme, type ThemePreference} from '../../shared/theme/ThemeProvider';
import {SHORTCUTS} from '../../app/shell/shortcuts';
import {Icon, type IconName} from '../../shared/ui/Icon';
import {IdChip} from '../../shared/ui/IdChip';
import {NotConfiguredState} from '../../shared/ui/NotConfiguredState';
import {PageHeader} from '../../shared/ui/PageHeader';
import {StatusBadge} from '../../shared/ui/StatusBadge';
import './settings.css';

const SECTIONS: {id: string; label: string; icon: IconName}[] = [
  {id: 'theme', label: 'Giao diện', icon: 'sun'},
  {id: 'session', label: 'Ngữ cảnh phiên', icon: 'user'},
  {id: 'refresh', label: 'Cập nhật dữ liệu', icon: 'refresh'},
  {id: 'system', label: 'Thông tin hệ thống', icon: 'info'},
  {id: 'keys', label: 'Phím tắt', icon: 'kbd'},
];

const LIGHT = {canvas: '#F7F8FA', surf: '#FFFFFF', line: '#E3E6EB', bar: '#CDD2DA', acc: '#4F46E5'};
const DARK = {canvas: '#0B0D12', surf: '#12151C', line: '#262B36', bar: '#343B49', acc: '#6366F1'};
type Palette = typeof LIGHT;
const THEMES: {value: ThemePreference; label: string; layers: {palette: Palette; clip?: string}[]}[] = [
  {value: 'light', label: 'Sáng', layers: [{palette: LIGHT}]},
  {value: 'dark', label: 'Tối', layers: [{palette: DARK}]},
  {value: 'system', label: 'Theo hệ điều hành', layers: [{palette: LIGHT, clip: 'inset(0 50% 0 0)'}, {palette: DARK, clip: 'inset(0 0 0 50%)'}]},
];

const INTERVALS: {key: keyof typeof INTERVAL_OPTIONS; label: string; hint: string}[] = [
  {key: 'runningSeconds', label: 'Trang đang chạy', hint: 'Run, hàng đợi, tổng quan'},
  {key: 'progressSeconds', label: 'Tiến độ giai đoạn', hint: 'Thanh tiến độ, điều phối'},
  {key: 'staticSeconds', label: 'Trang tĩnh', hint: 'Catalog, policy, audit'},
];

const SAMPLE = [['3f2a9c1e', 'Google Drive', '120'], ['91c0e2d4', 'MongoDB', '10'], ['b7e51a02', 'SharePoint', '4']] as const;

const COMMANDS: {label: string; roles: readonly string[]}[] = [
  {label: 'Resync Layer 3', roles: COMMAND_ROLES.layer3Resync},
  {label: 'Xem trạng thái Layer 3', roles: COMMAND_ROLES.layer3Status},
  {label: 'Duyệt asset, publish', roles: COMMAND_ROLES.candidateDecision},
  {label: 'Quyết định review M08', roles: COMMAND_ROLES.m08ReviewDecision},
];

const DEPENDENCIES = [
  ['operational_database', 'PostgreSQL vận hành'],
  ['migration', 'Migration'],
  ['broker', 'Broker Redis'],
] as const;

interface Draft extends UiPreferences {
  principalId: string;
  roles: readonly string[];
  accessToken: string;
}

function sameRoles(left: readonly string[], right: readonly string[]) {
  return left.length === right.length && left.every(role => right.includes(role));
}

export function SettingsPage() {
  const {session, update} = useSession();
  const {preference, setPreference} = useTheme();
  const health = useQuery(queries.health());

  const [saved, setSaved] = useState<Draft>(() => ({...getPreferences(), principalId: session.principalId, roles: session.roles, accessToken: session.accessToken ?? ''}));
  const [savedTheme, setSavedTheme] = useState<ThemePreference>(preference);
  const [draft, setDraft] = useState<Draft>(saved);
  const [justSaved, setJustSaved] = useState(false);
  const [active, setActive] = useState('theme');

  const dirty = draft.density !== saved.density || draft.runningSeconds !== saved.runningSeconds
    || draft.progressSeconds !== saved.progressSeconds || draft.staticSeconds !== saved.staticSeconds
    || draft.pauseWhenHidden !== saved.pauseWhenHidden || draft.principalId !== saved.principalId
    || !sameRoles(draft.roles, saved.roles) || draft.accessToken !== saved.accessToken || preference !== savedTheme;

  const patch = (next: Partial<Draft>) => { setDraft(current => ({...current, ...next})); setJustSaved(false); };
  const toggleRole = (role: string) => patch({
    roles: draft.roles.includes(role) ? draft.roles.filter(item => item !== role) : [...draft.roles, role],
  });
  const noRoles = draft.roles.length === 0;
  const principalBlank = draft.principalId.trim() === '';

  const save = () => {
    if (noRoles || principalBlank) return;
    setPreferences({density: draft.density, runningSeconds: draft.runningSeconds, progressSeconds: draft.progressSeconds, staticSeconds: draft.staticSeconds, pauseWhenHidden: draft.pauseWhenHidden});
    if (draft.principalId !== saved.principalId || !sameRoles(draft.roles, saved.roles) || draft.accessToken !== saved.accessToken) {
      update({organizationId: session.organizationId, principalId: draft.principalId.trim(), roles: draft.roles, accessToken: draft.accessToken});
    }
    setSaved(draft);
    setSavedTheme(preference);
    setJustSaved(true);
  };
  const revert = () => { setDraft(saved); setPreference(savedTheme); setJustSaved(false); };
  const reset = () => { patch({...DEFAULT_PREFERENCES}); setPreference('light'); };

  const goTo = (id: string) => {
    setActive(id);
    document.getElementById(`settings-${id}`)?.scrollIntoView?.({behavior: 'smooth', block: 'start'});
  };

  const pseudoSession = {...session, roles: draft.roles};
  const rowHeight = draft.density === 'compact' ? 36 : 44;
  const data = health.data;

  return (
    <div className="st">
      <PageHeader
        overline="L5 · Quản trị"
        title="Thiết lập"
        description="Tùy chọn hiển thị, ngữ cảnh phiên và tần suất cập nhật của console trên trình duyệt này."
        actions={<button type="button" className="dp-btn" onClick={reset}>Đặt về mặc định</button>}
      />
      <div className="st__grid">
        <nav className="st__nav" aria-label="Mục thiết lập">
          {SECTIONS.map(section => (
            <a
              key={section.id}
              href={`#settings-${section.id}`}
              className={`st__nav-item${active === section.id ? ' is-active' : ''}`}
              aria-current={active === section.id ? 'true' : undefined}
              onClick={event => { event.preventDefault(); goTo(section.id); }}
            >
              <Icon name={section.icon} size={16} />{section.label}
            </a>
          ))}
        </nav>
        <div className="st__sections">
          <Card id="theme" title="Giao diện" description="Chọn chủ đề màu, mật độ bảng và ngôn ngữ hiển thị.">
            <div role="radiogroup" aria-label="Chủ đề" className="st__themes">
              {THEMES.map(theme => {
                const on = preference === theme.value;
                return (
                  <button key={theme.value} type="button" role="radio" aria-checked={on} className={`st__theme${on ? ' is-on' : ''}`} onClick={() => { setPreference(theme.value); setJustSaved(false); }}>
                    <span className="st__thumb" aria-hidden="true">
                      {theme.layers.map(({palette, clip}) => (
                        <span key={palette.canvas} className="st__thumb-layer" style={{background: palette.canvas, clipPath: clip}}>
                          <span className="st__thumb-side" style={{background: palette.surf, borderColor: palette.line}}>
                            <i style={{top: 22, width: '55%', background: palette.acc}} /><i style={{top: 34, width: '40%', background: palette.bar}} /><i style={{top: 46, width: '48%', background: palette.bar}} />
                          </span>
                          <span className="st__thumb-top" style={{background: palette.surf, borderColor: palette.line}} />
                          <span className="st__thumb-card" style={{left: '32%', top: 26, width: '30%', height: 22, background: palette.surf, borderColor: palette.line}} />
                          <span className="st__thumb-card" style={{left: '66%', top: 26, width: '28%', height: 22, background: palette.surf, borderColor: palette.line}} />
                          <span className="st__thumb-card" style={{left: '32%', right: '6%', top: 54, height: 20, background: palette.surf, borderColor: palette.line}} />
                        </span>
                      ))}
                    </span>
                    <span className="st__radio-row"><span className="st__radio" />{theme.label}</span>
                  </button>
                );
              })}
            </div>
            <Field label="Mật độ bảng" hint="Chiều cao dòng trong bảng dữ liệu">
              <div className="st__stack">
                <div role="radiogroup" aria-label="Mật độ" className="st__segmented">
                  {([['compact', 'Gọn (36px)'], ['comfortable', 'Thoáng (44px)']] as [Density, string][]).map(([value, label]) => (
                    <button key={value} type="button" role="radio" aria-checked={draft.density === value} onClick={() => patch({density: value})}>{label}</button>
                  ))}
                </div>
                <div className="st__sample" aria-hidden="true">
                  {SAMPLE.map(([id, name, count], index) => (
                    <div key={id} className="st__sample-row" style={{height: rowHeight, borderTopWidth: index ? 1 : 0}}>
                      <span className="st__mono st__muted">{id}</span><span style={{flex: 1}}>{name}</span><span className="st__mono st__faint">{count}</span>
                    </div>
                  ))}
                </div>
              </div>
            </Field>
            <Field label="Ngôn ngữ" hint="Cố định ở bản này">
              <div className="st__stack st__stack--tight">
                <div className="st__input st__input--disabled" aria-disabled="true"><span style={{flex: 1}}>Tiếng Việt</span><Icon name="lock" size={14} /></div>
                <span className="st__help">Console chỉ có bản tiếng Việt; chưa hỗ trợ ngôn ngữ khác.</span>
              </div>
            </Field>
          </Card>

          <Card id="session" title="Ngữ cảnh phiên" description="Danh tính và quyền mà console gửi kèm mỗi lệnh gọi Management API.">
            <div role="note" className="st__note">
              <Icon name="tri" size={16} />
              <span><b>Môi trường development:</b> danh tính được gửi bằng header <code>X-Organization-ID</code>, <code>X-Principal-ID</code>, <code>X-Roles</code>; chưa có OIDC. Khi gateway bật chế độ <code>local_token</code>, cần nhập access token: máy chủ sẽ quyết định principal và chỉ cho phép thu hẹp vai trò. Lưu thay đổi sẽ tải lại mọi dữ liệu theo danh tính mới.</span>
            </div>
            <Field label="Organization ID" hint="Chỉ đọc">
              <div className="st__input st__input--readonly st__mono"><span style={{flex: 1}}>{session.organizationId}</span><Icon name="lock" size={14} /></div>
            </Field>
            <Field label="Access token" hint="Authorization: Bearer (chế độ local_token)" htmlFor="st-token">
              <div className="st__stack st__stack--tight">
                <input id="st-token" type="password" autoComplete="off" className="st__input st__mono" value={draft.accessToken} placeholder="Để trống ở chế độ development_headers" onChange={event => patch({accessToken: event.target.value})} />
                <span className="st__help">Token cục bộ của API (file <code>dev_token_file</code>); chỉ lưu trên trình duyệt này.</span>
              </div>
            </Field>
            <Field label="Principal" hint="Giá trị X-Principal-ID" htmlFor="st-principal">
              <div className="st__stack st__stack--tight">
                <input id="st-principal" className="st__input st__mono" value={draft.principalId} aria-invalid={principalBlank} onChange={event => patch({principalId: event.target.value})} />
                {principalBlank ? <span className="st__error">Principal không được để trống.</span> : null}
              </div>
            </Field>
            <Field label="Roles" hint="Giá trị X-Roles" top>
              <div className="st__stack st__stack--tight">
                <div className="st__roles">
                  {MANAGEMENT_ROLES.map(role => {
                    const on = draft.roles.includes(role);
                    return (
                      <label key={role} className={`st__role${on ? ' is-on' : ''}`}>
                        <input type="checkbox" checked={on} onChange={() => toggleRole(role)} />{role}
                      </label>
                    );
                  })}
                </div>
                {noRoles ? <span className="st__error">Chọn ít nhất một role.</span> : null}
              </div>
            </Field>
            <div className="st__stack">
              <span className="dp-overline">Quyền cần cho từng lệnh</span>
              <div className="st__table" role="table" aria-label="Quyền cần cho từng lệnh">
                <div className="st__tr st__tr--head" role="row"><span role="columnheader">Lệnh</span><span role="columnheader">Role cần</span><span role="columnheader">Phiên hiện tại</span></div>
                {COMMANDS.map(command => {
                  const ok = hasAnyRole(pseudoSession, command.roles);
                  return (
                    <div key={command.label} className="st__tr" role="row">
                      <span role="cell">{command.label}</span>
                      <span role="cell" className="st__mono st__muted">{command.roles.join(' / ')}</span>
                      <span role="cell"><StatusBadge code={ok ? 'ELIGIBLE' : 'DENIED'} label={ok ? 'Được phép' : 'Thiếu quyền'} size="sm" /></span>
                    </div>
                  );
                })}
              </div>
            </div>
          </Card>

          <Card id="refresh" title="Cập nhật dữ liệu" description="Tần suất tự làm mới theo loại trang. Trạng thái sức khỏe hệ thống luôn làm mới mỗi 10 giây.">
            {INTERVALS.map(interval => (
              <Field key={interval.key} label={interval.label} hint={interval.hint} htmlFor={`st-${interval.key}`}>
                <select id={`st-${interval.key}`} className="st__input st__select" value={draft[interval.key]} onChange={event => patch({[interval.key]: Number(event.target.value)})}>
                  {INTERVAL_OPTIONS[interval.key].map(seconds => <option key={seconds} value={seconds}>{seconds} giây</option>)}
                </select>
              </Field>
            ))}
            <div className="st__divider">
              <Field label="Tạm dừng khi tab bị ẩn" hint="Giảm tải cho Management API">
                <button type="button" role="switch" aria-checked={draft.pauseWhenHidden} aria-label="Tạm dừng khi tab bị ẩn" className="st__switch" onClick={() => patch({pauseWhenHidden: !draft.pauseWhenHidden})}><span /></button>
              </Field>
            </div>
          </Card>

          <Card id="system" title="Thông tin hệ thống" description={data ? `Lấy từ Health API lúc ${new Intl.DateTimeFormat('vi-VN', {hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false, timeZone: 'Asia/Ho_Chi_Minh'}).format(new Date(data.observed_at))}.` : 'Lấy từ Health API.'}>
            {health.isPending ? <div className="dp-skeleton" style={{height: 180}} /> : null}
            {health.isError ? <NotConfiguredState title="Không đọc được Health API" code={(health.error as {code?: string} | null)?.code ?? 'HEALTH_UNAVAILABLE'} /> : null}
            {data ? (
              <>
                <div className="st__table">
                  {([
                    ['application', data.application.application_name],
                    ['version', data.application.application_version],
                    ['source_revision', data.application.source_revision, 12],
                    ['schema', data.schema_version],
                    ['observed_at', data.observed_at],
                    ['correlation_id', data.correlation_id, 8],
                  ] as [string, string, number?][]).map(([key, value, head]) => (
                    <div key={key} className="st__kv">
                      <span className="st__mono st__faint">{key}</span>
                      <span className="st__kv-value">{head ? <IdChip value={value} head={head} tail={4} /> : <span className="st__mono">{value}</span>}</span>
                    </div>
                  ))}
                </div>
                <div className="st__stack">
                  <span className="dp-overline">Migration heads được hỗ trợ</span>
                  <div className="st__chips">
                    {data.application.supported_migration_heads.length === 0
                      ? <span className="st__help">API không công bố migration head.</span>
                      : data.application.supported_migration_heads.map(head => <span key={head} className="st__chip st__mono">{head}</span>)}
                  </div>
                </div>
                <div className="st__stack st__stack--tight">
                  <span className="dp-overline">Kiểm tra phụ thuộc</span>
                  {DEPENDENCIES.map(([key, name]) => {
                    const check = healthChecks(data)[key];
                    return (
                      <div key={key} className="st__dep">
                        <span style={{flex: 1, fontWeight: 500}}>{name}</span>
                        <StatusBadge code={check.status} label={check.status} size="sm" />
                        <span className="st__mono st__faint st__ms">{check.duration_ms} ms</span>
                      </div>
                    );
                  })}
                </div>
              </>
            ) : null}
          </Card>

          <Card id="keys" title="Phím tắt" description="Phím tắt hoạt động ở mọi trang, trừ khi đang nhập văn bản.">
            <div className="st__keys">
              {SHORTCUTS.map(shortcut => (
                <div key={shortcut.description} className="st__key-row">
                  <span className="st__key-seq">
                    {shortcut.keys.map((key, index) => (
                      <span key={key} className="st__key-part">
                        {index > 0 && shortcut.sequence ? <span className="st__faint st__then">rồi</span> : null}
                        <kbd>{key}</kbd>
                      </span>
                    ))}
                  </span>
                  <span>{shortcut.description}</span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
      {dirty || justSaved ? (
        <div role="status" className="st__bar">
          <span className={`st__bar-text${dirty ? ' is-dirty' : ' is-saved'}`}><span aria-hidden="true" />{dirty ? 'Có thay đổi chưa lưu' : 'Đã lưu thiết lập'}</span>
          {dirty ? (
            <>
              <button type="button" className="dp-btn" onClick={revert}>Hoàn tác</button>
              <button type="button" className="dp-btn dp-btn--primary" onClick={save} aria-disabled={noRoles || principalBlank}>Lưu thiết lập</button>
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function Card({id, title, description, children}: {id: string; title: string; description: string; children: ReactNode}) {
  return (
    <section id={`settings-${id}`} className="st__card" aria-labelledby={`settings-${id}-title`}>
      <div className="st__card-head"><h2 id={`settings-${id}-title`}>{title}</h2><p>{description}</p></div>
      <div className="st__card-body">{children}</div>
    </section>
  );
}

function Field({label, hint, htmlFor, top, children}: {label: string; hint: string; htmlFor?: string; top?: boolean; children: ReactNode}) {
  return (
    <div className={`st__field${top ? ' st__field--top' : ''}`}>
      <div className="st__field-label">{htmlFor ? <label htmlFor={htmlFor}>{label}</label> : <span>{label}</span>}<small>{hint}</small></div>
      <div>{children}</div>
    </div>
  );
}
