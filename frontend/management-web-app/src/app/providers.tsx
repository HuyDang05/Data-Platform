import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App} from 'antd';
import type {PropsWithChildren} from 'react';
import {isApiError} from '../shared/api/errors';
import {SessionProvider} from '../shared/api/SessionProvider';
import {ThemeProvider} from '../shared/theme/ThemeProvider';

export function createQueryClient() {
  return new QueryClient({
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
