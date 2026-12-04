import {MutationCache, QueryCache, QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App} from 'antd';
import type {PropsWithChildren} from 'react';
import {isApiError} from '../shared/api/errors';
import {SessionProvider} from '../shared/api/SessionProvider';
import {ThemeProvider} from '../shared/theme/ThemeProvider';

/** The administrator changed this role's permissions or the session ended: re-read the profile. */
const ACCESS_CHANGED_CODES = new Set(['FEATURE_LOCKED', 'AUTHENTICATION_REQUIRED']);

export function createQueryClient() {
  const onError = (error: unknown) => {
    if (isApiError(error) && ACCESS_CHANGED_CODES.has(error.code)) void client.invalidateQueries({queryKey: ['auth-me']});
  };
  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({onError: (error, query) => { if (query.queryKey[0] !== 'auth-me') onError(error); }}),
    mutationCache: new MutationCache({onError}),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // Never retry what a retry cannot fix (not configured, forbidden, invalid, contract drift).
        retry: (failureCount, error) => {
          if (isApiError(error) && ['not-configured', 'forbidden', 'unauthorized', 'invalid', 'not-found', 'contract'].includes(error.kind)) return false;
          return failureCount < 3;
        },
        retryDelay: attempt => Math.min(500 * 2 ** attempt, 2_000),
        refetchOnWindowFocus: false,
        refetchIntervalInBackground: false,
      },
      mutations: {retry: false},
    },
  });
  return client;
}

const queryClient = createQueryClient();

export function Providers({children, client = queryClient}: PropsWithChildren<{client?: QueryClient}>) {
  return (
    <ThemeProvider>
      <App>
        <QueryClientProvider client={client}>
          <SessionProvider>{children}</SessionProvider>
        </QueryClientProvider>
      </App>
    </ThemeProvider>
  );
}
