import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {render, screen} from '@testing-library/react';
import {MemoryRouter, Route, Routes} from 'react-router-dom';
import {beforeEach, expect, it, vi} from 'vitest';
import {ConnectorDetailPage} from './ConnectorDetailPage';

const {getConnector} = vi.hoisted(() => ({getConnector: vi.fn()}));

vi.mock('../../api/management', () => ({getConnector}));

beforeEach(() => {
  getConnector.mockResolvedValue({
    key: 'google-drive',
    name_en: 'Google Drive',
    name_vi: null,
    provider: 'Google',
    project_scope: 'THESIS_CORE',
    runtime_status: 'AVAILABLE',
    native_category: 'DOCUMENT_STORAGE',
    native_capabilities: ['DRIVE', 'FOLDER', 'FILE_METADATA'],
    accepted_data_kinds: ['UNSTRUCTURED_FILE'],
    adapter_available: true,
    config_schema_version: '1.0',
    icon_ref: 'connector:google-drive',
    documentation_summary: 'Google Drive connector definition.',
    allowed_actions: ['VIEW', 'CREATE_SOURCE', 'VALIDATE', 'DISCOVER'],
    disabled_reason: null,
  });
});

it('links create connection to a wizard preselected for this connector', async () => {
  render(
    <MemoryRouter initialEntries={['/connectors/google-drive']}>
      <QueryClientProvider client={new QueryClient({defaultOptions: {queries: {retry: false}}})}>
        <Routes>
          <Route path="/connectors/:connectorKey" element={<ConnectorDetailPage />} />
        </Routes>
      </QueryClientProvider>
    </MemoryRouter>,
  );

  expect(await screen.findByRole('link', {name: /Tạo kết nối/})).toHaveAttribute(
    'href',
    '/sources/new?connector=google-drive',
  );
  expect(screen.getByRole('img', {name: 'Google Drive logo'})).toHaveAttribute(
    'data-connector-key',
    'google-drive',
  );
});
