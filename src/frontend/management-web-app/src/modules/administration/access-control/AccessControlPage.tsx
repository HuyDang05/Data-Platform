import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Fragment, useState} from 'react';
import {
  getAccessControl, resetAccountPassword, saveRoleFeatures, updateAccount,
  type AccessControlState, type ManagedAccount,
} from '../../../shared/api/access';
import {isApiError} from '../../../shared/api/errors';
import {MANAGEMENT_ROLES} from '../../../shared/api/session';
import {useSession} from '../../../shared/api/SessionProvider';
import {roleName} from '../../../shared/labels/platformLabels';
import {Icon} from '../../../shared/ui/Icon';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {
  changeCount, changedRoles, defaultMatrix, editableRoles, generatePassword, sections, serverMatrix, setRow, toggle,
  type RoleFeatures,
} from './access-control.model';
import './access-control.css';

const QUERY_KEY = ['access-control'];
type Tab = 'permissions' | 'accounts';

function formatWhen(iso: string | null | undefined) {
  if (!iso) return '—';
  return new Intl.DateTimeFormat('en-GB', {dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Ho_Chi_Minh'}).format(new Date(iso));
}

function errorText(error: unknown): string {
  if (isApiError(error)) {
    if (error.code === 'ACCESS_REVISION_CONFLICT') return 'Someone else changed the permissions. The latest version has been loaded — review and save again.';
    return error.message;
  }
  return 'The change could not be saved.';
}

export function AccessControlPage() {
  const {isAdmin} = useSession();
  const queryClient = useQueryClient();
  const state = useQuery({queryKey: QUERY_KEY, queryFn: ({signal}) => getAccessControl(signal), enabled: isAdmin});
  const [tab, setTab] = useState<Tab>('permissions');

  const apply = (next: AccessControlState) => {
    queryClient.setQueryData(QUERY_KEY, next);
    void queryClient.invalidateQueries({queryKey: ['auth-me']});
  };

  if (!isAdmin) {
    return (
      <>
        <PageHeader title="Access Control" description="Role permissions and internal accounts" />
        <NotConfiguredState title="Only the platform administrator manages access" code="MANAGEMENT_FORBIDDEN" />
      </>
    );
  }

  const data = state.data;
  return (
    <div className="ac">
      <PageHeader
        title="Access Control"
        description="Choose what each role can open and run. Signed-in users see the change within 15 seconds; the gateway enforces it immediately."
        live={data ? <p className="ac__meta">Revision {data.revision} · last changed {formatWhen(data.updated_at)} by <span className="ac__mono">{data.updated_by ?? '—'}</span></p> : null}
      />
      <div className="ac__tabs" role="tablist" aria-label="Access control sections">
        {([['permissions', 'Role permissions', 'shield'], ['accounts', 'Accounts', 'user']] as const).map(([key, label, icon]) => (
          <button key={key} type="button" role="tab" aria-selected={tab === key} className={`ac__tab${tab === key ? ' is-on' : ''}`} onClick={() => setTab(key)}>
            <Icon name={icon} size={15} />{label}{key === 'accounts' && data ? <span className="ac__count">{data.accounts.length}</span> : null}
          </button>
        ))}
      </div>
      {state.isPending ? <div className="dp-skeleton" style={{height: 420}} /> : null}
      {state.isError ? <NotConfiguredState title="Could not load access control" code={isApiError(state.error) ? state.error.code : 'ACCESS_CONTROL_UNAVAILABLE'} /> : null}
      {data && tab === 'permissions' ? <PermissionMatrix key={data.revision} state={data} onSaved={apply} onConflict={() => void state.refetch()} /> : null}
      {data && tab === 'accounts' ? <Accounts state={data} onSaved={apply} /> : null}
    </div>
  );
}

function PermissionMatrix({state, onSaved, onConflict}: {state: AccessControlState; onSaved: (next: AccessControlState) => void; onConflict: () => void}) {
  const saved = serverMatrix(state);
  const roles = editableRoles(state);
  const [draft, setDraft] = useState<RoleFeatures>(saved);
  const [error, setError] = useState<string | null>(null);
  const changes = changeCount(draft, saved);
  const defaults = defaultMatrix(state);
  const atDefaults = changeCount(draft, defaults) === 0;

  const save = useMutation({
    mutationFn: () => saveRoleFeatures(changedRoles(draft, saved), state.revision),
    onSuccess: next => { setError(null); onSaved(next); },
    onError: failure => {
      setError(errorText(failure));
      if (isApiError(failure) && failure.code === 'ACCESS_REVISION_CONFLICT') onConflict();
    },
  });

  const total = state.catalog.length;
  return (
    <section className="ac__panel" aria-label="Role permissions">
      <div className="ac__toolbar">
        <div className="ac__legend">
          <span><span className="ac__swatch is-on" />Granted</span>
          <span><span className="ac__swatch" />Locked</span>
          <span><Icon name="lock" size={12} />Administrator always has full access</span>
        </div>
        <div className="ac__actions">
          <button type="button" className="dp-btn dp-btn--sm" disabled={atDefaults || save.isPending} onClick={() => setDraft(defaults)}>Restore defaults</button>
          <button type="button" className="dp-btn dp-btn--sm" disabled={changes === 0 || save.isPending} onClick={() => { setDraft(saved); setError(null); }}>Discard</button>
          <button type="button" className="dp-btn dp-btn--sm dp-btn--primary" disabled={changes === 0 || save.isPending} onClick={() => save.mutate()}>
            {save.isPending ? 'Saving…' : changes ? `Save ${changes} change${changes > 1 ? 's' : ''}` : 'Saved'}
          </button>
        </div>
      </div>
      {error ? <div className="ac__error" role="alert"><Icon name="alert" size={15} />{error}</div> : null}
      <div className="ac__matrix-wrap">
        <table className="ac__matrix">
          <thead>
            <tr>
              <th scope="col" className="ac__feature-col">Feature</th>
              <th scope="col" className="ac__role-col ac__role-col--admin"><span>{roleName('PLATFORM_ADMIN')}</span><small>{total}/{total}</small></th>
              {roles.map(role => (
                <th key={role} scope="col" className="ac__role-col"><span>{roleName(role)}</span><small>{(draft[role] ?? []).length}/{total}</small></th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sections(state.catalog).map(section => (
              <Fragment key={section.kind}>
                <tr className="ac__section"><th scope="rowgroup" colSpan={roles.length + 2}>{section.title}</th></tr>
                {section.groups.map(group => (
                  <Fragment key={`${section.kind}-${group.group}`}>
                    <tr className="ac__group"><th scope="rowgroup" colSpan={roles.length + 2}>{group.group}</th></tr>
                    {group.features.map(feature => {
                      const all = roles.every(role => (draft[role] ?? []).includes(feature.key));
                      return (
                        <tr key={feature.key} className="ac__row">
                          <th scope="row" className="ac__feature">
                            <span className="ac__feature-name">
                              <Icon name={feature.kind === 'screen' ? 'dash' : 'zap'} size={13} />{feature.label}
                              <button type="button" className="ac__row-toggle" onClick={() => setDraft(current => setRow(current, roles, feature.key, !all))}>{all ? 'Lock for all' : 'Grant to all'}</button>
                            </span>
                            <small>{feature.description}</small>
                          </th>
                          <td className="ac__cell ac__cell--admin"><span className="ac__fixed" title="Administrator always has full access"><Icon name="check" size={14} /></span></td>
                          {roles.map(role => {
                            const on = (draft[role] ?? []).includes(feature.key);
                            const changed = on !== (saved[role] ?? []).includes(feature.key);
                            return (
                              <td key={role} className={`ac__cell${changed ? ' is-changed' : ''}`}>
                                <label className={`ac__check${on ? ' is-on' : ''}`} title={on ? 'Granted — click to lock' : 'Locked — click to grant'}>
                                  <input type="checkbox" checked={on} onChange={() => setDraft(current => toggle(current, role, feature.key))} aria-label={`${feature.label} for ${roleName(role)}`} />
                                  <Icon name={on ? 'check' : 'lock'} size={13} />
                                </label>
                              </td>
                            );
                          })}
                        </tr>
                      );
                    })}
                  </Fragment>
                ))}
              </Fragment>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Accounts({state, onSaved}: {state: AccessControlState; onSaved: (next: AccessControlState) => void}) {
  const {access} = useSession();
  const [error, setError] = useState<string | null>(null);
  const [resetting, setResetting] = useState<ManagedAccount | null>(null);
  const change = useMutation({
    mutationFn: ({username, patch}: {username: string; patch: {role?: string; enabled?: boolean}}) => updateAccount(username, patch, state.revision),
    onSuccess: next => { setError(null); onSaved(next); },
    onError: failure => setError(errorText(failure)),
  });

  return (
    <section className="ac__panel" aria-label="Accounts">
      <div className="ac__toolbar">
        <p className="ac__hint"><Icon name="info" size={14} />Accounts are internal and issued by the administrator; there is no self-registration. Changing a role or disabling an account takes effect on the next request.</p>
      </div>
      {error ? <div className="ac__error" role="alert"><Icon name="alert" size={15} />{error}</div> : null}
      <table className="ac__accounts">
        <thead>
          <tr><th scope="col">Account</th><th scope="col">Role</th><th scope="col">Status</th><th scope="col">Last change</th><th scope="col"><span className="dp-sr-only">Actions</span></th></tr>
        </thead>
        <tbody>
          {state.accounts.map(account => {
            const self = account.username === access?.username;
            return (
              <tr key={account.username}>
                <td>
                  <div className="ac__who">
                    <span className="ac__avatar">{account.display_name.slice(0, 2).toUpperCase()}</span>
                    <span><strong>{account.display_name}{self ? <span className="ac__you">you</span> : null}</strong><small className="ac__mono">{account.username}</small></span>
                  </div>
                </td>
                <td>
                  <select
                    className="ac__select"
                    value={account.role}
                    disabled={self || change.isPending}
                    title={self ? 'You cannot change your own role' : undefined}
                    aria-label={`Role of ${account.username}`}
                    onChange={event => change.mutate({username: account.username, patch: {role: event.target.value}})}
                  >
                    {MANAGEMENT_ROLES.map(role => <option key={role} value={role}>{roleName(role)}</option>)}
                  </select>
                </td>
                <td>
                  <div className="ac__status">
                  <button
                    type="button"
                    role="switch"
                    aria-checked={account.enabled}
                    aria-label={`${account.enabled ? 'Disable' : 'Enable'} ${account.username}`}
                    className="ac__switch"
                    disabled={self || change.isPending}
                    title={self ? 'You cannot disable your own account' : undefined}
                    onClick={() => change.mutate({username: account.username, patch: {enabled: !account.enabled}})}
                  ><span /></button>
                  <StatusBadge code={account.enabled ? 'ACTIVE' : 'DISABLED'} label={account.enabled ? 'Active' : 'Disabled'} size="sm" />
                  </div>
                </td>
                <td className="ac__muted">{formatWhen(account.updated_at)}</td>
                <td className="ac__right">
                  <button type="button" className="dp-btn dp-btn--sm" onClick={() => setResetting(account)}><Icon name="lock" size={13} />Reset password</button>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {resetting ? <ResetPassword account={resetting} onClose={() => setResetting(null)} onSaved={onSaved} /> : null}
    </section>
  );
}

function ResetPassword({account, onClose, onSaved}: {account: ManagedAccount; onClose: () => void; onSaved: (next: AccessControlState) => void}) {
  const [password, setPassword] = useState(generatePassword);
  const [done, setDone] = useState(false);
  const reset = useMutation({
    mutationFn: () => resetAccountPassword(account.username, password),
    onSuccess: next => { onSaved(next); setDone(true); },
  });
  const tooShort = password.length < 8;
  return (
    <div className="ac__modal-backdrop" role="presentation" onClick={onClose}>
      <div className="ac__modal" role="dialog" aria-modal="true" aria-labelledby="ac-reset-title" onClick={event => event.stopPropagation()}>
        <h2 id="ac-reset-title">Reset password — {account.display_name}</h2>
        {done ? (
          <>
            <p>The new password for <b className="ac__mono">{account.username}</b> is active and every existing session of this account has ended. Hand it over securely; it is not shown again.</p>
            <code className="ac__secret">{password}</code>
            <div className="ac__modal-actions"><button type="button" className="dp-btn dp-btn--primary" onClick={onClose}>Done</button></div>
          </>
        ) : (
          <>
            <p>Signs the account out everywhere. At least 8 characters.</p>
            <div className="ac__pw">
              <input className="ac__input ac__mono" value={password} onChange={event => setPassword(event.target.value)} aria-label="New password" aria-invalid={tooShort} />
              <button type="button" className="dp-btn dp-btn--sm" onClick={() => setPassword(generatePassword())}><Icon name="refresh" size={13} />Generate</button>
            </div>
            {tooShort ? <span className="ac__field-error">Use at least 8 characters.</span> : null}
            {reset.isError ? <div className="ac__error" role="alert"><Icon name="alert" size={15} />{errorText(reset.error)}</div> : null}
            <div className="ac__modal-actions">
              <button type="button" className="dp-btn" onClick={onClose}>Cancel</button>
              <button type="button" className="dp-btn dp-btn--primary" disabled={tooShort || reset.isPending} onClick={() => reset.mutate()}>{reset.isPending ? 'Saving…' : 'Set password'}</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
