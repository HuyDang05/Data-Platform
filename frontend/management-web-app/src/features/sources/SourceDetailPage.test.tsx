import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {fireEvent, render, screen} from '@testing-library/react';
import {MemoryRouter, Route, Routes} from 'react-router-dom';
import {beforeEach, expect, it, vi} from 'vitest';
import {SourceDetailPage} from './SourceDetailPage';

const api = vi.hoisted(() => ({
  getSource: vi.fn(),
  requestRun: vi.fn(),
  getRuns: vi.fn(),
  getCandidates: vi.fn(),
  getManifests: vi.fn(),
  getLayer2Runs: vi.fn(),
  processLayer2Manifest: vi.fn(),
}));
vi.mock('../../api/management', () => api);

function renderPage() {
  return render(<MemoryRouter initialEntries={['/sources/source-1']}><QueryClientProvider client={new QueryClient({defaultOptions:{queries:{retry:false}}})}><Routes><Route path="/sources/:sourceId" element={<SourceDetailPage/>}/></Routes></QueryClientProvider></MemoryRouter>);
}

beforeEach(() => {
  vi.clearAllMocks();
  api.getRuns.mockResolvedValue({items: []});
  api.getCandidates.mockResolvedValue({items: []});
  api.getManifests.mockResolvedValue({items: []});
  api.getLayer2Runs.mockResolvedValue({items: [], next_cursor: null});
  api.getSource.mockResolvedValue({
    source_id:'source-1',source_key:'drive-finance',display_name:'Drive Finance',connector_key:'google-drive',connector_name:'Google Drive',lifecycle:'DRAFT',validation_state:'SUCCEEDED',discovery_state:'SUCCEEDED',technical_owner_id:'data-team',updated_at:'2026-10-23T00:00:00Z',credential_ref:'credential-ref-only',allowed_actions:['VALIDATE','DISCOVER'],configuration_versions:[{version_no:1,credential_ref_id:'credential-ref-only',endpoint:{shared_drive_id:null}}],
    assets:[{asset_id:'asset-1',source_id:'source-1',kind:'FILE',identity:'gdrive://drive/file-1',parent:'gdrive://drive/root',hierarchy:[{kind:'DRIVE',identity:'gdrive://drive'},{kind:'ROOT',identity:'gdrive://drive/root'},{kind:'FILE',identity:'gdrive://drive/file-1'}],technical_metadata:{name:'report.pdf',mime_type:'application/pdf'},eligibility_state:'ELIGIBLE',eligibility_reason:'MIME_ALLOWED_FOR_LAYER2_HANDOFF',fact_origin:'DISCOVERED',provenance:{discovery_run_id:'run-1'},publishable_asset:true,candidate_id:'candidate-1',candidate_checksum:'a'.repeat(64),candidate_version:'INITIAL',candidate_created_at:'2026-10-23T00:00:00Z',policy_version:'asset-eligibility-v1'}],
  });
});

it('reads persisted backend assets without auto-starting discovery', async () => {
  renderPage();
  await screen.findByRole('heading',{name:'Drive Finance'});
  fireEvent.click(screen.getByRole('tab',{name:'Data model / Assets'}));
  expect(await screen.findByText('Google Drive metadata tree')).toBeInTheDocument();
  expect(screen.getByText('report.pdf')).toBeInTheDocument();
  expect(api.getSource).toHaveBeenCalledWith('source-1');
  expect(api.requestRun).not.toHaveBeenCalled();
});

it('masks credential references and never renders credential material', async () => {
  renderPage();
  await screen.findByRole('heading',{name:'Drive Finance'});
  fireEvent.click(screen.getByRole('tab',{name:'Cấu hình đã sanitize'}));
  expect(await screen.findAllByText(/••••only/)).not.toHaveLength(0);
  expect(screen.queryByText('service_account_json')).not.toBeInTheDocument();
});

it('shows a backend error state instead of inventing assets or actions', async () => {
  api.getSource.mockRejectedValueOnce(new Error('backend unavailable'));
  renderPage();
  expect(await screen.findByText('Không tải được nguồn')).toBeInTheDocument();
  expect(screen.getByText('backend unavailable')).toBeInTheDocument();
  expect(api.requestRun).not.toHaveBeenCalled();
});
