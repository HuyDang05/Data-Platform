import {useQuery} from '@tanstack/react-query';
import {useEffect} from 'react';
import {Navigate, Outlet, useLocation} from 'react-router-dom';
import {getAccessProfile, getAuthConfig} from '../shared/api/access';
import {isApiError} from '../shared/api/errors';
import {useSession} from '../shared/api/SessionProvider';

/** How often the signed-in profile is re-read, so the administrator's changes apply quickly. */
export const ACCESS_REFRESH_MS = 15_000;

export const authQueries = {
  config: () => ({queryKey: ['auth-config'], queryFn: ({signal}: {signal: AbortSignal}) => getAuthConfig(signal), staleTime: Infinity, retry: 1}),
  me: (token: string | undefined) => ({
    queryKey: ['auth-me', token ?? ''],
    queryFn: ({signal}: {signal: AbortSignal}) => getAccessProfile(signal),
    refetchInterval: ACCESS_REFRESH_MS,
    refetchOnWindowFocus: true,
    retry: false,
  }),
};

function Splash({text}: {text: string}) {
  return <p role="status" aria-live="polite" style={{padding: 24}}>{text}</p>;
}

/**
 * Sign-in gate of the Control Plane. In the gateway's `accounts` mode every screen needs a
 * session; the profile (role + granted features) is re-read every 15 s and after any
 * FEATURE_LOCKED answer. Other identity modes keep the development behaviour.
 */
export function AuthGate() {
  const location = useLocation();
  const {session, access, setAccess, reset} = useSession();
  const config = useQuery(authQueries.config());
  const required = config.data?.sign_in_required === true;
  const token = session.accessToken;
  const me = useQuery({...authQueries.me(token), enabled: required && Boolean(token)});
  const unauthorized = isApiError(me.error) && me.error.kind === 'unauthorized';

  useEffect(() => {
    if (me.data) setAccess(me.data);
  }, [me.data, setAccess]);
  useEffect(() => {
    if (!unauthorized) return;
    setAccess(null);
    reset();
  }, [unauthorized, setAccess, reset]);

  if (config.isPending) return <Splash text="Loading…" />;
  if (!required) return <Outlet />;
  if (!token || unauthorized) {
    const next = `${location.pathname}${location.search}`;
    return <Navigate to={next && next !== '/' ? `/login?next=${encodeURIComponent(next)}` : '/login'} replace />;
  }
  if (!me.data && !access) {
    return me.isError
      ? <Splash text="Cannot verify your session — the Management API is unreachable. Retrying…" />
      : <Splash text="Checking your session…" />;
  }
  return <Outlet />;
}
