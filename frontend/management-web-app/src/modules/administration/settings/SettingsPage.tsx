import {useQuery} from '@tanstack/react-query';
import {useState, type ReactNode} from 'react';
import {useNavigate} from 'react-router-dom';
import {NAV_ITEMS} from '../../../app/shell/navigation';
import {isMatrixAction, type ActionKey} from '../../../shared/api/access';
import {COMMAND_ROLES, hasAnyRole, healthChecks, MANAGEMENT_ROLES} from '../../../shared/api';
import {queries} from '../../../shared/api/queries';
import {useSession} from '../../../shared/api/SessionProvider';
import {
  DEFAULT_PREFERENCES, getPreferences, INTERVAL_OPTIONS, setPreferences, type Density, type UiPreferences,
} from '../../../shared/preferences/preferences';
import {useTheme, type ThemePreference} from '../../../shared/theme/ThemeProvider';
import {SHORTCUTS} from '../../../app/shell/shortcuts';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import './settings.css';
import {roleName} from '../../../shared/labels/platformLabels';

const SECTIONS: {id: string; label: string; icon: IconName}[] = [
  {id: 'theme', label: 'Appearance', icon: 'sun'},
  {id: 'session', label: 'Session context', icon: 'user'},
  {id: 'refresh', label: 'Data refresh', icon: 'refresh'},
  {id: 'system', label: 'System information', icon: 'info'},
  {id: 'keys', label: 'Keyboard shortcuts', icon: 'kbd'},
];

const LIGHT = {canvas: '#F7F8FA', surf: '#FFFFFF', line: '#E3E6EB', bar: '#CDD2DA', acc: '#4F46E5'};
const DARK = {canvas: '#0B0D12', surf: '#12151C', line: '#262B36', bar: '#343B49', acc: '#6366F1'};
type Palette = typeof LIGHT;
const THEMES: {value: ThemePreference; label: string; layers: {palette: Palette; clip?: string}[]}[] = [
  {value: 'light', label: 'Light', layers: [{palette: LIGHT}]},
  {value: 'dark', label: 'Dark', layers: [{palette: DARK}]},
  {value: 'system', label: 'System', layers: [{palette: LIGHT, clip: 'inset(0 50% 0 0)'}, {palette: DARK, clip: 'inset(0 0 0 50%)'}]},
];

const INTERVALS: {key: keyof typeof INTERVAL_OPTIONS; label: string; hint: string}[] = [
  {key: 'runningSeconds', label: 'Live pages', hint: 'Runs, queues, overview'},
  {key: 'progressSeconds', label: 'Stage progress', hint: 'Progress bars, orchestration'},
  {key: 'staticSeconds', label: 'Static pages', hint: 'Catalog, policy, audit'},
];

const SAMPLE = [['3f2a9c1e', 'Google Drive', '120'], ['91c0e2d4', 'MongoDB', '10'], ['b7e51a02', 'SharePoint', '4']] as const;

const COMMANDS: {label: string; action: ActionKey; roles?: readonly string[]}[] = [
  {label: 'Create source', action: 'sourceCreate'},
  {label: 'Validate / discover source', action: 'sourceRun'},
  {label: 'Review assets, publish', action: 'candidateDecision', roles: COMMAND_ROLES.candidateDecision},
  {label: 'Control processing runs', action: 'runControl'},
  {label: 'Start stages', action: 'stageStart'},
  {label: 'Review processing results', action: 'm08ReviewDecision', roles: COMMAND_ROLES.m08ReviewDecision},
  {label: 'Resync knowledge store', action: 'layer3Resync', roles: COMMAND_ROLES.layer3Resync},
  {label: 'View knowledge store status', action: 'layer3Status', roles: COMMAND_ROLES.layer3Status},
  {label: 'Ask knowledge questions', action: 'knowledgeQuery'},
];

const DEPENDENCIES = [
  ['operational_database', 'Database'],
  ['migration', 'Database schema'],
  ['broker', 'Task queue'],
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
  const {session, update, access, can, canView, signOut} = useSession();
  const navigate = useNavigate();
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
        title="Settings"
        description="Appearance, account and refresh rates in this browser"
        actions={<button type="button" className="dp-btn" onClick={reset}>Reset to defaults</button>}
      />
      <div className="st__grid">
        <nav className="st__nav" aria-label="Settings sections">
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
          <Card id="theme" title="Appearance" description="Choose color theme, table density and display language.">
            <div role="radiogroup" aria-label="Subject" className="st__themes">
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
            <Field label="Table density" hint="Row height in data tables">
              <div className="st__stack">
                <div role="radiogroup" aria-label="Density" className="st__segmented">
                  {([['compact', 'Compact (36px)'], ['comfortable', 'Comfortable (44px)']] as [Density, string][]).map(([value, label]) => (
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
            <Field label="Language" hint="Fixed in this build">
              <div className="st__stack st__stack--tight">
                <div className="st__input st__input--disabled" aria-disabled="true"><span style={{flex: 1}}>English</span><Icon name="lock" size={14} /></div>
                <span className="st__help">The console is available in English only.</span>
              </div>
            </Field>
          </Card>

          {access ? (
          <Card id="session" title="Account & permissions" description="Your signed-in account. Permissions are managed by the platform administrator.">
            <Field label="Name"><div className="st__input st__input--readonly"><span style={{flex: 1}}>{access.display_name}</span><Icon name="lock" size={14} /></div></Field>
            <Field label="Username"><div className="st__input st__input--readonly st__mono"><span style={{flex: 1}}>{access.username}</span><Icon name="lock" size={14} /></div></Field>
            <Field label="Role"><div className="st__input st__input--readonly"><span style={{flex: 1}}>{roleName(access.role)}</span><Icon name="lock" size={14} /></div></Field>
            <Field label="Organization"><div className="st__input st__input--readonly st__mono"><span style={{flex: 1}}>{access.organization_id}</span><Icon name="lock" size={14} /></div></Field>
            <div className="st__stack">
              <span className="dp-overline">What your role can do</span>
              <div className="st__table" role="table" aria-label="Your permissions">
                <div className="st__tr st__tr--head" role="row"><span role="columnheader">Feature</span><span role="columnheader">Type</span><span role="columnheader">Access</span></div>
                {NAV_ITEMS.filter(item => !item.adminOnly && item.key !== 'overview').map(item => {
                  const ok = canView(item.key);
                  return (
                    <div key={item.key} className="st__tr" role="row">
                      <span role="cell">{item.label}</span><span role="cell" className="st__muted">Screen</span>
                      <span role="cell"><StatusBadge code={ok ? 'ELIGIBLE' : 'DENIED'} label={ok ? 'Allowed' : 'Locked'} size="sm" /></span>
                    </div>
                  );
                })}
                {COMMANDS.filter(command => isMatrixAction(command.action)).map(command => {
                  const ok = can(command.action);
                  return (
                    <div key={command.label} className="st__tr" role="row">
                      <span role="cell">{command.label}</span><span role="cell" className="st__muted">Command</span>
                      <span role="cell"><StatusBadge code={ok ? 'ELIGIBLE' : 'DENIED'} label={ok ? 'Allowed' : 'Locked'} size="sm" /></span>
                    </div>
                  );
                })}
              </div>
            </div>
            <div><button type="button" className="dp-btn" onClick={() => { void signOut().then(() => navigate('/login', {replace: true})); }}><Icon name="arrow" size={14} />Sign out</button></div>
          </Card>
          ) : (
          <Card id="session" title="Account & roles" description="Identity and roles used for every action.">
            <div role="note" className="st__note">
              <Icon name="tri" size={16} />
              <span><b>Development environment:</b> no sign-in; identity comes from the settings below. Saving reloads data under the new identity.</span>
            </div>
            <Field label="Organization" hint="Read-only">
              <div className="st__input st__input--readonly st__mono"><span style={{flex: 1}}>{session.organizationId}</span><Icon name="lock" size={14} /></div>
            </Field>
            <Field label="Access token" hint="Only when the server requires it" htmlFor="st-token">
              <div className="st__stack st__stack--tight">
                <input id="st-token" type="password" autoComplete="off" className="st__input st__mono" value={draft.accessToken} placeholder="Leave empty if unused" onChange={event => patch({accessToken: event.target.value})} />
                <span className="st__help">Local API token (file <code>dev_token_file</code>); stored only in this browser.</span>
              </div>
            </Field>
            <Field label="User" htmlFor="st-principal">
              <div className="st__stack st__stack--tight">
                <input id="st-principal" className="st__input st__mono" value={draft.principalId} aria-invalid={principalBlank} onChange={event => patch({principalId: event.target.value})} />
                {principalBlank ? <span className="st__error">User cannot be empty.</span> : null}
              </div>
            </Field>
            <Field label="Role" top>
              <div className="st__stack st__stack--tight">
                <div className="st__roles">
                  {MANAGEMENT_ROLES.map(role => {
                    const on = draft.roles.includes(role);
                    return (
                      <label key={role} className={`st__role${on ? ' is-on' : ''}`}>
                        <input type="checkbox" checked={on} onChange={() => toggleRole(role)} />{roleName(role)}
                      </label>
                    );
                  })}
                </div>
                {noRoles ? <span className="st__error">Select at least one role.</span> : null}
              </div>
            </Field>
            <div className="st__stack">
              <span className="dp-overline">Roles required per command</span>
              <div className="st__table" role="table" aria-label="Roles required per command">
                <div className="st__tr st__tr--head" role="row"><span role="columnheader">Action</span><span role="columnheader">Required role</span><span role="columnheader">You</span></div>
                {COMMANDS.filter(command => command.roles).map(command => {
                  const ok = hasAnyRole(pseudoSession, command.roles ?? []);
                  return (
                    <div key={command.label} className="st__tr" role="row">
                      <span role="cell">{command.label}</span>
                      <span role="cell" className="st__muted">{(command.roles ?? []).map(roleName).join(' / ')}</span>
                      <span role="cell"><StatusBadge code={ok ? 'ELIGIBLE' : 'DENIED'} label={ok ? 'Allowed' : 'Missing role'} size="sm" /></span>
                    </div>
                  );
                })}
              </div>
            </div>
          </Card>
          )}

          <Card id="refresh" title="Data refresh" description="Auto-refresh rate by page type. System health always refreshes every 10 seconds.">
            {INTERVALS.map(interval => (
              <Field key={interval.key} label={interval.label} hint={interval.hint} htmlFor={`st-${interval.key}`}>
                <select id={`st-${interval.key}`} className="st__input st__select" value={draft[interval.key]} onChange={event => patch({[interval.key]: Number(event.target.value)})}>
                  {INTERVAL_OPTIONS[interval.key].map(seconds => <option key={seconds} value={seconds}>{seconds} seconds</option>)}
                </select>
              </Field>
            ))}
            <div className="st__divider">
              <Field label="Pause when tab is hidden" hint="Reduces server load">
                <button type="button" role="switch" aria-checked={draft.pauseWhenHidden} aria-label="Pause when tab is hidden" className="st__switch" onClick={() => patch({pauseWhenHidden: !draft.pauseWhenHidden})}><span /></button>
              </Field>
            </div>
          </Card>

          <Card id="system" title="System information" description="Versions and component status.">
            {health.isPending ? <div className="dp-skeleton" style={{height: 180}} /> : null}
            {health.isError ? <NotConfiguredState title="Could not read system information" code={(health.error as {code?: string} | null)?.code ?? 'HEALTH_UNAVAILABLE'} /> : null}
            {data ? (
              <>
                <div className="st__table">
                  {([
                    ['Application', data.application.name ?? '—'],
                    ['Version', data.application.version ?? '—'],
                    ['Build', data.application.source_revision, 12],
                    ['Schema migrations', data.application.supported_migration_heads.join(', ') || '—'],
                  ] as [string, string, number?][]).map(([key, value, head]) => (
                    <div key={key} className="st__kv">
                      <span className="st__faint">{key}</span>
                      <span className="st__kv-value">{head ? <IdChip value={value} head={head} tail={4} /> : <span className="st__mono">{value}</span>}</span>
                    </div>
                  ))}
                </div>
                <div className="st__stack st__stack--tight">
                  <span className="dp-overline">Components</span>
                  {DEPENDENCIES.map(([key, name]) => {
                    const check = healthChecks(data)[key];
                    return (
                      <div key={key} className="st__dep">
                        <span style={{flex: 1, fontWeight: 500}}>{name}</span>
                        <StatusBadge code={check.status} size="sm" />
                      </div>
                    );
                  })}
                </div>
              </>
            ) : null}
          </Card>

          <Card id="keys" title="Keyboard shortcuts" description="Shortcuts work on every page except while typing.">
            <div className="st__keys">
              {SHORTCUTS.map(shortcut => (
                <div key={shortcut.description} className="st__key-row">
                  <span className="st__key-seq">
                    {shortcut.keys.map((key, index) => (
                      <span key={key} className="st__key-part">
                        {index > 0 && shortcut.sequence ? <span className="st__faint st__then">then</span> : null}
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
          <span className={`st__bar-text${dirty ? ' is-dirty' : ' is-saved'}`}><span aria-hidden="true" />{dirty ? 'Unsaved changes' : 'Settings saved'}</span>
          {dirty ? (
            <>
              <button type="button" className="dp-btn" onClick={revert}>Undo</button>
              <button type="button" className="dp-btn dp-btn--primary" onClick={save} aria-disabled={noRoles || principalBlank}>Save settings</button>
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

function Field({label, hint, htmlFor, top, children}: {label: string; hint?: string; htmlFor?: string; top?: boolean; children: ReactNode}) {
  return (
    <div className={`st__field${top ? ' st__field--top' : ''}`}>
      <div className="st__field-label">{htmlFor ? <label htmlFor={htmlFor}>{label}</label> : <span>{label}</span>}{hint ? <small>{hint}</small> : null}</div>
      <div>{children}</div>
    </div>
  );
}
