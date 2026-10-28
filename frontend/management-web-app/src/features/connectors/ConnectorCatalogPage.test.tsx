import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {render, screen} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {expect, it, vi} from 'vitest';
import {ConnectorCatalogPage} from './ConnectorCatalogPage';

const {items} = vi.hoisted(() => ({items: Array.from({length: 15}, (_, index) => ({key: `connector-${index}`, name_en: `Connector ${index}`, provider: 'Provider', project_scope: index < 6 ? 'THESIS_CORE' as const : 'CATALOG_ONLY' as const, runtime_status: 'NOT_IMPLEMENTED' as const, native_category: 'NOSQL_DATABASE' as const, native_capabilities: ['DATABASE'], accepted_data_kinds: index < 6 ? ['NOSQL' as const] : [], adapter_available: false, config_schema_version: null, icon_ref: `connector:${index}`, documentation_summary: 'Connector definition.', allowed_actions: ['VIEW' as const], disabled_reason: 'Không thể tạo kết nối.'}))}));
vi.mock('../../api/management', () => ({getConnectors: vi.fn().mockResolvedValue({items, next_cursor: null})}));

it('renders exactly 15 governed cards without a create action', async () => {
  render(<MemoryRouter><QueryClientProvider client={new QueryClient()}><ConnectorCatalogPage /></QueryClientProvider></MemoryRouter>);
  expect(await screen.findAllByTestId('connector-card')).toHaveLength(15);
  expect(screen.getAllByTestId('connector-logo')).toHaveLength(15);
  expect(screen.queryByRole('button', {name: /tạo kết nối/i})).not.toBeInTheDocument();
  expect(screen.getByText('15 / 15 connectors')).toBeInTheDocument();
});
