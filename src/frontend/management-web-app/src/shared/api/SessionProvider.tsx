import {useQueryClient} from '@tanstack/react-query';
import {createContext, useCallback, useContext, useMemo, useState, useSyncExternalStore, type PropsWithChildren} from 'react';
import {canRun, canView, signOut as requestSignOut, type AccessProfile, type ActionKey} from './access';
import {getSession, resetSession, setSession, subscribeSession, type SessionIdentity} from './session';

interface SessionContextValue {
  session: SessionIdentity;
  /** Signed-in account and its granted features (gateway `accounts` mode); null otherwise. */
  access: AccessProfile | null;
  update: (next: SessionIdentity) => void;
  reset: () => void;
  setAccess: (profile: AccessProfile | null) => void;
  /** Whether a command is unlocked for the current identity. */
  can: (action: ActionKey) => boolean;
  /** Whether a sidebar screen is unlocked for the current identity. */
  canView: (screenKey: string) => boolean;
  isAdmin: boolean;
  signOut: () => Promise<void>;
}

const SessionContext = createContext<SessionContextValue | null>(null);

function sameProfile(left: AccessProfile | null, right: AccessProfile | null) {
  if (left === right) return true;
  if (!left || !right) return false;
  return left.username === right.username && left.role === right.role && left.revision === right.revision
    && left.features.length === right.features.length && left.features.every(item => right.features.includes(item));
}

export function SessionProvider({children}: PropsWithChildren) {
  const session = useSyncExternalStore(subscribeSession, getSession, getSession);
  const queryClient = useQueryClient();
  const [access, setAccessState] = useState<AccessProfile | null>(null);
  const update = useCallback((next: SessionIdentity) => {
    setSession(next);
    // Every projection is organization/role scoped: never show the previous identity's data.
    void queryClient.invalidateQueries();
  }, [queryClient]);
  const reset = useCallback(() => {
    resetSession();
    void queryClient.invalidateQueries();
  }, [queryClient]);
  const setAccess = useCallback((profile: AccessProfile | null) => {
    setAccessState(current => (sameProfile(current, profile) ? current : profile));
  }, []);
  const signOut = useCallback(async () => {
    await requestSignOut();
    setAccessState(null);
    resetSession();
    queryClient.clear();
  }, [queryClient]);
  const value = useMemo<SessionContextValue>(() => ({
    session,
    access,
    update,
    reset,
    setAccess,
    can: action => canRun(access, session, action),
    canView: screenKey => canView(access, screenKey),
    isAdmin: access?.is_admin ?? false,
    signOut,
  }), [session, access, update, reset, setAccess, signOut]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error('useSession must be used inside <SessionProvider>');
  return value;
}
