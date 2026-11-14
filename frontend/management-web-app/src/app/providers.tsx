import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App, ConfigProvider} from 'antd';
import type {PropsWithChildren} from 'react';

export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        retry: 3,
        retryDelay: attempt => Math.min(500 * 2 ** attempt, 2_000),
        refetchOnWindowFocus: false,
      },
      mutations: {retry: false},
    },
  });
}

const queryClient = createQueryClient();

export function Providers({children}: PropsWithChildren) {
  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: '#0877c9', colorInfo: '#0877c9', colorSuccess: '#16825d',
          colorWarning: '#b86b00', colorError: '#c53f46', colorBgLayout: '#f3f7fb',
          colorText: '#132238', colorTextSecondary: '#4b5d70', colorTextTertiary: '#526174',
          colorTextPlaceholder: '#5b6675',
          colorLink: '#005fa3', colorLinkHover: '#004a80', borderRadius: 10,
          fontFamily: "Inter, 'Segoe UI', sans-serif",
        },
        components: {Card: {headerBg: '#ffffff'}, Button: {controlHeight: 40}},
      }}
    >
      <App><QueryClientProvider client={queryClient}>{children}</QueryClientProvider></App>
    </ConfigProvider>
  );
}
