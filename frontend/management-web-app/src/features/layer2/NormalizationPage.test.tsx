import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {render, screen} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {describe, expect, it, vi} from 'vitest';
import * as management from '../../api/management';
import {Layer2NormalizationPage} from './NormalizationPage';

vi.mock('../../api/management', () => ({
  activateNormalizationPolicy: vi.fn(), createNormalizationAssignment: vi.fn(),
  createNormalizationPolicy: vi.fn(), decideSchemaBaseline: vi.fn(),
  getNormalizationAssignments: vi.fn(), getNormalizationDuplicateGroups: vi.fn(),
  getNormalizationObservations: vi.fn(), getNormalizationPolicies: vi.fn(),
  getSchemaBaselines: vi.fn(),
}));

describe('Layer2NormalizationPage', () => {
  it('shows governed policy metadata without raw values', async () => {
    vi.mocked(management.getNormalizationPolicies).mockResolvedValue({items: [{
      identity: 'MAPPING:customer:1.0', kind: 'MAPPING', state: 'ACTIVE',
      checksum: 'a'.repeat(64), revision: 1,
    }]});
    vi.mocked(management.getNormalizationAssignments).mockResolvedValue({items: []});
    vi.mocked(management.getSchemaBaselines).mockResolvedValue({items: []});
    vi.mocked(management.getNormalizationObservations).mockResolvedValue({items: []});
    vi.mocked(management.getNormalizationDuplicateGroups).mockResolvedValue({items: []});
    const client = new QueryClient({defaultOptions: {queries: {retry: false}}});

    render(<AntApp><QueryClientProvider client={client}><MemoryRouter><Layer2NormalizationPage /></MemoryRouter></QueryClientProvider></AntApp>);

    expect(await screen.findByText('MAPPING:customer:1.0')).toBeInTheDocument();
    expect(screen.getByText('Cleaning & normalization')).toBeInTheDocument();
    expect(screen.queryByText('raw-value-secret')).not.toBeInTheDocument();
  });
});
