import {useQuery} from '@tanstack/react-query';
import {useState, type FormEvent} from 'react';
import {Navigate, useNavigate, useSearchParams} from 'react-router-dom';
import {authQueries} from '../../../app/AuthGate';
import {signIn} from '../../../shared/api/access';
import {isApiError} from '../../../shared/api/errors';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import '../../../shared/ui/ui.css';
import './login.css';

const HIGHLIGHTS: {icon: IconName; title: string; text: string}[] = [
  {icon: 'db', title: 'Integrate', text: 'MongoDB records and Google Drive documents under one registry.'},
  {icon: 'workflow', title: 'Process', text: 'Extraction, entity resolution, semantics and a quality gate.'},
  {icon: 'chat', title: 'Serve', text: 'Governed, evidence-backed knowledge queries with PII masking.'},
];

function failureText(error: unknown): string {
  if (!isApiError(error)) return 'Sign-in failed. Try again.';
  switch (error.code) {
    case 'INVALID_CREDENTIALS': return 'Incorrect username or password.';
    case 'ACCOUNT_TEMPORARILY_LOCKED': return `Too many failed attempts. ${error.message.replace(/^too many failed sign-ins; /, '').replace(/^./, c => c.toUpperCase())}.`;
    case 'ACCOUNTS_NOT_PROVISIONED': return 'No accounts are provisioned yet. Ask the platform administrator.';
    case 'NETWORK_UNREACHABLE': return 'Cannot reach the Management API.';
    default: return error.message || 'Sign-in failed. Try again.';
  }
}

/** Only allow in-app destinations after sign-in (never an external URL). */
function safeNext(value: string | null): string {
  return value && value.startsWith('/') && !value.startsWith('//') && !value.startsWith('/login') ? value : '/';
}

export function LoginPage() {
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const {update, setAccess} = useSession();
  const config = useQuery(authQueries.config());
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [reveal, setReveal] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (config.data && !config.data.sign_in_required) return <Navigate to="/" replace />;

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!username.trim() || !password || busy) return;
    setBusy(true);
    setError(null);
    try {
      const result = await signIn(username.trim(), password);
      update({
        organizationId: result.account.organization_id,
        principalId: result.account.username,
        roles: [result.account.role],
        accessToken: result.access_token,
      });
      setAccess(result.account);
      void navigate(safeNext(params.get('next')), {replace: true});
    } catch (failure) {
      setError(failureText(failure));
      setPassword('');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="lg">
      <aside className="lg__brand" aria-hidden="true">
        <div className="lg__brand-top">
          <span className="lg__logo"><Icon name="logo" size={22} /></span>
          <span className="lg__brand-name"><strong>Data Platform</strong><span>Management console</span></span>
        </div>
        <div className="lg__brand-body">
          <h2>From heterogeneous sources to governed knowledge.</h2>
          <ul>
            {HIGHLIGHTS.map(item => (
              <li key={item.title}>
                <span className="lg__hl-icon"><Icon name={item.icon} size={16} /></span>
                <span><b>{item.title}</b>{item.text}</span>
              </li>
            ))}
          </ul>
        </div>
        <span className="lg__brand-foot">Internal platform · authorised personnel only</span>
      </aside>

      <main className="lg__main">
        <form className="lg__card" onSubmit={event => { void submit(event); }} aria-labelledby="lg-title" noValidate>
          <div className="lg__head">
            <span className="lg__logo lg__logo--sm"><Icon name="logo" size={18} /></span>
            <h1 id="lg-title">Sign in</h1>
            <p>Use the account issued by your platform administrator.</p>
          </div>

          {error ? (
            <div className="lg__error" role="alert"><Icon name="alert" size={16} /><span>{error}</span></div>
          ) : null}

          <label className="lg__field">
            <span>Username</span>
            <span className="lg__input">
              <Icon name="user" size={16} />
              <input
                name="username"
                autoComplete="username"
                autoFocus
                value={username}
                onChange={event => setUsername(event.target.value)}
                placeholder="e.g. operator"
                aria-invalid={error !== null}
              />
            </span>
          </label>

          <label className="lg__field">
            <span>Password</span>
            <span className="lg__input">
              <Icon name="lock" size={16} />
              <input
                name="password"
                type={reveal ? 'text' : 'password'}
                autoComplete="current-password"
                value={password}
                onChange={event => setPassword(event.target.value)}
                aria-invalid={error !== null}
              />
              <button type="button" className="lg__reveal" aria-label={reveal ? 'Hide password' : 'Show password'} onClick={() => setReveal(value => !value)}>
                <Icon name={reveal ? 'eyeOff' : 'eye'} size={16} />
              </button>
            </span>
          </label>

          <button type="submit" className="dp-btn dp-btn--primary lg__submit" disabled={busy || !username.trim() || !password}>
            {busy ? 'Signing in…' : 'Sign in'}
          </button>

          <p className="lg__note">
            <Icon name="info" size={14} />
            <span>There is no self-registration. Forgotten passwords are reset by the platform administrator.</span>
          </p>
        </form>
      </main>
    </div>
  );
}
