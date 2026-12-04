import {cleanup, fireEvent, render, screen, within} from '@testing-library/react';
import {createMemoryRouter, RouterProvider} from 'react-router-dom';
import {afterEach, beforeEach, describe, expect, it, vi} from 'vitest';
import {createQueryClient, Providers} from '../../../app/providers';
import {ConnectorCatalogPage} from './ConnectorCatalogPage';
import {filterConnectors, NO_FILTERS} from '../../../shared/connectors/connectors.model';

const base = {provider: 'P', native_capabilities: ['DATABASE'], accepted_data_kinds: [], adapter_available: false, config_schema_version: null, documentation_summary: 'Mô tả.', allowed_actions: ['VIEW'], disabled_reason: 'Catalog visibility only.'};
const ITEMS = [
  {...base, key: 'mongodb', name_en: 'MongoDB', provider: 'MongoDB Inc.', project_scope: 'THESIS_CORE', runtime_status: 'AVAILABLE', native_category: 'NOSQL_DATABASE', native_capabilities: ['DATABASE', 'COLLECTION', 'VALIDATOR', 'CHANGE_STREAM'], accepted_data_kinds: ['NOSQL'], adapter_available: true, config_schema_version: '1.0', allowed_actions: ['VIEW', 'CREATE_SOURCE', 'VALIDATE', 'DISCOVER'], disabled_reason: null},
  {...base, key: 'apache-cassandra', name_en: 'Apache Cassandra', project_scope: 'CATALOG_ONLY', runtime_status: 'NOT_IMPLEMENTED', native_category: 'NOSQL_DATABASE'},
  {...base, key: 'box', name_en: 'Box', project_scope: 'CATALOG_ONLY', runtime_status: 'NOT_IMPLEMENTED', native_category: 'ENTERPRISE_DOCUMENT_STORAGE'},
];
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), {status, headers: {'Content-Type': 'application/json'}});

function renderPage(connectors: () => Response, entry = '/sources/connectors') {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input).split('?')[0] ?? '';
    if (url.endsWith('/connectors')) return connectors();
    if (url.endsWith('/sources')) return json({items: [{source_id: '8c1d5e07a3f24b91b6d0c45e92a7f813', display_name: 'mongo-thesis-corpus', connector_key: 'mongodb', lifecycle: 'ACTIVE'}]});
    return json({code: 'NOT_MOCKED'}, 404);
  }));
  const router = createMemoryRouter([
    {path: '/sources/connectors', element: <ConnectorCatalogPage />}, {path: '/sources/connectors/:connectorKey', element: <ConnectorCatalogPage />}, {path: '*', element: <p>khác</p>},
  ], {initialEntries: [entry]});
  renderPage.router = router;
  return render(<Providers client={createQueryClient()}><RouterProvider router={router} /></Providers>);
}

renderPage.router = undefined as ReturnType<typeof createMemoryRouter> | undefined;

beforeEach(() => localStorage.clear());
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

describe('[TC-UI-001][FR-15] Connector catalog', () => {
  it('splits thesis scope from catalog-only and only offers Tạo nguồn when allowed', async () => {
    renderPage(() => json({items: ITEMS}));
    const core = await screen.findByRole('region', {name: 'Supported'});
    expect(within(core).getByText('MongoDB')).toBeInTheDocument();
    expect(within(core).getByText('+1')).toBeInTheDocument();
    expect(within(core).getByRole('link', {name: /Create source/})).toHaveAttribute('href', '/sources/new?connector=mongodb');
    const ref = screen.getByRole('region', {name: 'Catalog only'});
    expect(within(core).getByText('Ready')).toBeInTheDocument();
    expect(within(ref).getAllByText('Reference only')).toHaveLength(2);
    expect(within(ref).queryByText('Catalog visibility only.')).toBeNull();
    expect(within(ref).queryByRole('link', {name: /Create source/})).toBeNull();
    expect(screen.getByText('Showing 3/3')).toBeInTheDocument();
  });

  it('filters by status and category, and clears', async () => {
    renderPage(() => json({items: ITEMS}));
    await screen.findByText('Apache Cassandra');
    fireEvent.click(screen.getByRole('radio', {name: /Available/}));
    expect(screen.queryByText('Apache Cassandra')).toBeNull();
    fireEvent.click(screen.getByRole('button', {name: 'Clear filters'}));
    fireEvent.click(screen.getByRole('button', {name: 'Enterprise document repository'}));
    expect(screen.getByText('Box')).toBeInTheDocument();
    expect(screen.queryByText('MongoDB')).toBeNull();
  });

  it('opens the drawer with real sources for an available connector and a view-only note otherwise', async () => {
    renderPage(() => json({items: ITEMS}));
    fireEvent.click(await screen.findByRole('button', {name: /MongoDB — Available/}));
    expect(await screen.findByText('mongo-thesis-corpus')).toBeInTheDocument();
    expect(screen.getByText('Create a source with this connector')).toBeInTheDocument();
    expect(renderPage.router?.state.location.pathname).toBe('/sources/connectors/mongodb');
    fireEvent.click(screen.getByRole('button', {name: /Close/i}));
    await vi.waitFor(() => expect(renderPage.router?.state.location.pathname).toBe('/sources/connectors'));
  });

  it('opens the drawer straight from a /sources/connectors/:key link', async () => {
    renderPage(() => json({items: ITEMS}), '/sources/connectors/mongodb');
    expect(await screen.findByText('Create a source with this connector')).toBeInTheDocument();
    expect(await screen.findByText('mongo-thesis-corpus')).toBeInTheDocument();
  });

  it('shows the view-only alert for a catalog-only connector', async () => {
    renderPage(() => json({items: ITEMS}));
    fireEvent.click(await screen.findByRole('button', {name: /Apache Cassandra — Not implemented/}));
    expect(await within(await screen.findByRole('dialog')).findByText('Catalog visibility only.')).toBeInTheDocument();
    expect(screen.queryByText('Create a source with this connector')).toBeNull();
    expect(await screen.findByText('No sources use this connector yet.')).toBeInTheDocument();
  });

  it('shows a retryable error without stale cards', async () => {
    renderPage(() => json({code: 'GATEWAY_FAILED', detail: 'boom'}, 400));
    expect(await screen.findByRole('alert', {}, {timeout: 15000})).toHaveTextContent('Could not load the connector catalog');
    expect(screen.queryByText('MongoDB')).toBeNull();
  });
});

describe('model', () => {
  it('matches name, provider, key and category label', () => {
    const items = ITEMS as never;
    expect(filterConnectors(items, {...NO_FILTERS, query: 'mongodb inc'})).toHaveLength(1);
    expect(filterConnectors(items, {...NO_FILTERS, query: 'document repository'})).toHaveLength(1);
  });
});
