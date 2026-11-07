import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {render, screen} from '@testing-library/react';
import {expect, it, vi} from 'vitest';
import {DashboardPage} from './DashboardPage';

vi.mock('../../api/management', () => ({getDashboard: vi.fn().mockResolvedValue({
  connector_count: 15,
  available_connector_count: 2,
  source_summary: {status: 'AVAILABLE', total: 3, by_lifecycle: {ACTIVE: 3}},
  run_summary: {status: 'AVAILABLE', total: 4, by_state: {SUCCEEDED: 4}},
  asset_summary: {status: 'AVAILABLE', total: 8, by_eligibility: {ELIGIBLE: 5, NEEDS_REVIEW: 1, OUT_OF_SCOPE: 2}},
  approval_summary: {status: 'AVAILABLE', awaiting_review: 1},
  platform_health: {status: 'AVAILABLE', health: 'DEGRADED'},
  recent_activity: [{
    timestamp: '2026-11-07T10:00:00Z',
    action: 'DISCOVERY_COMPLETED',
    resource: 'source-1',
    outcome: 'SUCCEEDED',
    correlation_id: 'correlation-1',
  }],
})}));

it('renders real operational metrics and explicit health', async () => {
  render(<QueryClientProvider client={new QueryClient()}><DashboardPage /></QueryClientProvider>);
  expect(await screen.findByText('15')).toBeInTheDocument();
  expect(screen.getByText('Candidate chờ review')).toBeInTheDocument();
  expect(screen.getByText('DEGRADED')).toBeInTheDocument();
  expect(screen.getByText('DISCOVERY_COMPLETED · SUCCEEDED')).toBeInTheDocument();
  expect(screen.queryByText('Source registry')).not.toBeInTheDocument();
});
