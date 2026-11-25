import {useQueryClient} from '@tanstack/react-query';
import {createContext, useCallback, useContext, useMemo, useSyncExternalStore, type PropsWithChildren} from 'react';
import {getSession, hasAnyRole, resetSession, setSession, subscribeSession, type SessionIdentity} from './session';

interface SessionContextValue {
  session: SessionIdentity;
  update: (next: SessionIdentity) => void;
  reset: () => void;
  can: (required: readonly string[]) => boolean;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({children}: PropsWithChildren) {
  const session = useSyncExternalStore(subscribeSession, getSession, getSession);
  const queryClient = useQueryClient();
  const update = useCallback((next: SessionIdentity) => {
    setSession(next);
    // Every projection is organization/role scoped: never show the previous identity's data.
    void queryClient.invalidateQueries();
  }, [queryClient]);
  const reset = useCallback(() => {
    resetSession();
    void queryClient.invalidateQueries();
  }, [queryClient]);
  const value = useMemo<SessionContextValue>(() => ({
    session,
    update,
    reset,
    can: required => hasAnyRole(session, required),
  }), [session, update, reset]);
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionContextValue {
  const value = useContext(SessionContext);
  if (!value) throw new Error('useSession must be used inside <SessionProvider>');
  return value;
}
