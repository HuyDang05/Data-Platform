import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {render, screen} from '@testing-library/react';
import {expect, it, vi} from 'vitest';
import {DashboardPage} from './DashboardPage';

vi.mock('../../api/management', () => ({getDashboard: vi.fn().mockResolvedValue({connector_count: 15, available_connector_count: 0, source_summary: {status: 'UNAVAILABLE'}, run_summary: {status: 'UNAVAILABLE'}})}));

it('renders real summary semantics and unavailable states', async () => {
  render(<QueryClientProvider client={new QueryClient()}><DashboardPage /></QueryClientProvider>);
  expect(await screen.findByText('15')).toBeInTheDocument();
  expect(screen.getAllByText('Chưa khả dụng').length).toBeGreaterThan(1);
  expect(screen.queryByText('Source registry')).not.toBeInTheDocument();
});
