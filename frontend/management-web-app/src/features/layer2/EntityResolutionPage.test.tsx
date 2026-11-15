import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {render, screen} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {describe, expect, it, vi} from 'vitest';
import * as management from '../../api/management';
import {Layer2EntityResolutionPage} from './EntityResolutionPage';

vi.mock('../../api/management', () => ({
  evaluateEntityResolutionPolicy: vi.fn(),
  getEntityResolutionCollection: vi.fn(),
  getEntityResolutionReadiness: vi.fn(),
  promoteEntityResolutionSegment: vi.fn(),
  startEntityResolution: vi.fn(),
}));

describe('Layer2EntityResolutionPage', () => {
  it('shows governed M05 metadata and keeps review actions read-only', async () => {
    vi.mocked(management.getEntityResolutionCollection).mockImplementation(async collection => ({
      items: collection === 'policies' ? [{identity: 'policy-safe-1', state: 'REVIEW_ONLY'}] : [],
      next_cursor: null,
    }));
    vi.mocked(management.getEntityResolutionReadiness).mockResolvedValue({items: [], minimum_sources: 2, ready_sources: 0});
    const client = new QueryClient({defaultOptions: {queries: {retry: false}}});

    render(<AntApp><QueryClientProvider client={client}><MemoryRouter><Layer2EntityResolutionPage /></MemoryRouter></QueryClientProvider></AntApp>);

    expect(await screen.findByText('policy-safe-1')).toBeInTheDocument();
    expect(screen.getByText('Entity resolution')).toBeInTheDocument();
    expect(screen.getByText('Đang chờ quy trình review của M08')).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Approve'})).not.toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Reject'})).not.toBeInTheDocument();
  });
});
