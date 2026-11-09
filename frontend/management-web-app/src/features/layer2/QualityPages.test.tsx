import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {cleanup, render, screen} from '@testing-library/react';
import type {ReactNode} from 'react';
import {MemoryRouter, Route, Routes} from 'react-router-dom';
import {afterEach, describe, expect, it, vi} from 'vitest';

import * as management from '../../api/management';
import {clearManagementToken, storeManagementToken} from '../../api/qualityAuth';
import {ReviewQueuePage, ReviewTaskPage} from './QualityPages';

vi.mock('../../api/management', () => ({
  changeReviewLease: vi.fn(), getQualityManifest: vi.fn(), getQualityReport: vi.fn(),
  getQualitySession: vi.fn(), getReviewEffect: vi.fn(), getReviewEvidence: vi.fn(),
  getReviewTask: vi.fn(), getReviewTasks: vi.fn(), reconcileQualityPublication: vi.fn(),
  revokeQualityManifest: vi.fn(), submitReviewDecision: vi.fn(),
  ManagementApiError: class ManagementApiError extends Error { status?: number },
}));

function renderPage(element: ReactNode, path = '/layer2/reviews') {
  const client = new QueryClient({defaultOptions: {queries: {retry: false}}});
  return render(<AntApp><QueryClientProvider client={client}><MemoryRouter initialEntries={[path]}><Routes><Route path="/layer2/reviews" element={element} /><Route path="/layer2/reviews/:taskId" element={element} /></Routes></MemoryRouter></QueryClientProvider></AntApp>);
}

afterEach(() => {
  cleanup();
  clearManagementToken();
  vi.clearAllMocks();
});

describe('M08 quality management pages', () => {
  it('requires a backend-validated bearer token instead of accepting browser roles', () => {
    renderPage(<ReviewQueuePage />);
    expect(screen.getByLabelText('Trusted bearer token')).toBeInTheDocument();
    expect(screen.getByText('Cần trusted bearer token')).toBeInTheDocument();
  });

  it('hides review actions when the trusted session lacks the required role', async () => {
    storeManagementToken('opaque-test-token');
    vi.mocked(management.getQualitySession).mockResolvedValue({principal_id: 'viewer-1', organization_id: 'org-1', roles: ['VIEWER'], scopes: ['quality:read']});
    vi.mocked(management.getReviewTask).mockResolvedValue({
      task_id: 'task-1', target_id: 'semantic-1', target_version: 3, generation: 2,
      required_role: 'REVIEWER', due_at: '2026-11-08T10:00:00Z', version: 4, state: 'OPEN',
      claimant_id: null, lease_id: null, lease_expires_at: null, owner_module: 'L2-M06',
      target_checksum: 'a'.repeat(64), root_run_id: 'run-1', cancellation_fence: 0,
    });
    vi.mocked(management.getReviewEvidence).mockResolvedValue({task_id: 'task-1', target_id: 'semantic-1', target_version: 3, generation: 2, preview: null, redaction: 'RAW_CONTENT_PII_AND_VECTORS_OMITTED'});
    renderPage(<ReviewTaskPage />, '/layer2/reviews/task-1');
    expect(await screen.findByText('Không có required role')).toBeInTheDocument();
    expect(screen.queryByRole('button', {name: 'Claim'})).not.toBeInTheDocument();
    expect(screen.getByText('RAW_CONTENT_PII_AND_VECTORS_OMITTED')).toBeInTheDocument();
  });
});
