import {QueryClient, QueryClientProvider} from '@tanstack/react-query';
import {App as AntApp} from 'antd';
import {fireEvent, render, screen} from '@testing-library/react';
import {MemoryRouter} from 'react-router-dom';
import {describe, expect, it, vi} from 'vitest';
import * as management from '../../api/management';
import {Layer2M04OutputPage} from './M04OutputPage';
import type {M04Output, M04OutputPage} from './m04OutputModel';
import type {Layer2Artifact, Layer2Asset, Layer2Run} from './model';

vi.mock('../../api/management', () => ({
  getLayer2Runs: vi.fn(), getLayer2RunOutputsByModule: vi.fn(), getLayer2RunAssets: vi.fn(),
  getM04OutputPage: vi.fn(), getM04OutputSummary: vi.fn(), getM04Observations: vi.fn(),
}));

const run = {
  run_id: 'run-1', root_run_id: 'run-1', replay_of_run_id: null, correlation_id: 'c', state: 'RUNNING',
  completion_label: null, revision: 1, source_id: 'src', source_display_name: 'Mongo bán hàng',
  manifest_id: 'm', manifest_version: 1, policy_id: 'p', policy_version: '1', deadline_at: '2026-11-17T00:00:00Z',
  step_counts: {}, current_modules: [], asset_count: 1, normalized_outputs: 1, entity_outputs: 0,
  completed_assets: 0, failed_assets: 0, in_progress_assets: 1, module_progress: {}, needs_review: 0,
  attempt_number: 1, attempt_count: 1, is_latest_attempt: true, is_historical: false, partial_output_count: 0,
  started_at: '2026-11-16T04:00:00Z',
} as Layer2Run;
const artifact = {
  schema_version: '1.0', artifact_id: 'art-1', artifact_kind: 'NORMALIZATION_BATCH', artifact_version: 1,
  checksum_sha256: 'a'.repeat(64), run_id: 'run-1', manifest_id: 'm', manifest_version: 1, asset_id: 'asset-1',
  asset_display_name: 'channel_customers', step_run_id: 'step-1', module_owner: 'L2-M04', upstream_artifact_ids: [],
  item_count: 2,
} as Layer2Artifact;
const asset = {asset_id: 'asset-1', data_kind: 'MONGODB_DOCUMENTS', mime_type: null} as Layer2Asset;

function field(path: string, state: string, value: unknown) {
  return {
    field_id: `${path}-${state}`, canonical_path: path, state, value_kind: state === 'VALID' ? 'TEXT' : null,
    display_value: value, empty_subtype: null, mapping_rule_id: path.slice(1), transformation_reason: 'POLICY_NORMALIZATION',
    source_paths: [path], evidence_count: 1, event_count: 0, observation_count: 0,
  };
}

function output(position: number): M04Output {
  const fields = [field('/source_id', 'VALID', `QH-CUST-${position}`), field('/email', 'INVALID', null)];
  return {
    position, output_id: `out-${position}`, message_type: 'NORMALIZED_RECORD', output_version: 1,
    completeness: 'REVIEW_REQUIRED', created_at: '2026-11-16T04:41:06Z', output_checksum: 'b'.repeat(64),
    lineage_root: 'c'.repeat(64), observation_root: 'd'.repeat(64), predecessor_output_id: null,
    normalization_policy: 'development-normalization@1.0', mapping_policy: 'development-mapping@1.0',
    input_kind: 'RAW_ENVELOPE_COLLECTION', field_count: 2, state_counts: {VALID: 1, INVALID: 1}, fields,
    raw: {output_id: `out-${position}`}, source_record_id: 'e'.repeat(64), rejected: false, rejection_codes: [],
    duplicate_group_ids: [], values: {'/source_id': `QH-CUST-${position}`, '/email': null},
    review_reasons: [{code: 'INVALID_FORMAT', canonical_path: '/email', source_path: '/email', expected_type: 'EMAIL'}],
  };
}

function replayOf(position: number, primary: string): M04Output {
  return {
    ...output(position),
    duplicate_group_ids: ['f'.repeat(64)],
    review_reasons: [{code: 'DUPLICATE_REPLAY', canonical_path: '/', related_source_id: primary}],
  };
}

function primaryCopy(position: number): M04Output {
  return {...output(position), completeness: 'COMPLETE', duplicate_group_ids: ['f'.repeat(64)], review_reasons: []};
}

describe('Layer2M04OutputPage', () => {
  it('shows the normalized values and field states of a sealed M04 batch', async () => {
    vi.mocked(management.getLayer2Runs).mockResolvedValue({items: [run], next_cursor: null});
    vi.mocked(management.getLayer2RunOutputsByModule).mockResolvedValue({items: [artifact], next_cursor: null});
    vi.mocked(management.getLayer2RunAssets).mockResolvedValue({items: [asset], next_cursor: null});
    const page: M04OutputPage = {
      run_id: 'run-1', step_run_id: 'step-1', asset_id: 'asset-1', asset_display_name: 'channel_customers',
      source_display_name: 'Mongo bán hàng', data_kind: 'MONGODB_DOCUMENTS', artifact_id: 'art-1',
      artifact_checksum: 'a'.repeat(64), batch_id: 'batch-1', output_kind: 'NORMALIZED_RECORD', output_count: 2,
      root_checksum: 'a'.repeat(64), position_start: 0, items: [output(0), output(1), primaryCopy(2), replayOf(3, 'QH-EVR-000000001')], next_cursor: null,
    };
    vi.mocked(management.getM04OutputPage).mockResolvedValue(page);
    const client = new QueryClient({defaultOptions: {queries: {retry: false}}});

    render(<AntApp><QueryClientProvider client={client}><MemoryRouter initialEntries={['/layer2/m04-outputs?run=run-1&artifact=art-1']}><Layer2M04OutputPage /></MemoryRouter></QueryClientProvider></AntApp>);

    expect(await screen.findByText('QH-CUST-0')).toBeInTheDocument();
    expect(screen.getByText('QH-CUST-1')).toBeInTheDocument();
    expect(screen.getAllByText('Không hợp lệ').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Email sai định dạng (/email)').length).toBe(2);
    expect(screen.getByText('Bản lặp của QH-EVR-000000001')).toBeInTheDocument();
    expect(screen.getAllByText('Đầy đủ').length).toBe(1);
    expect(screen.queryByText('Cần review')).not.toBeInTheDocument();
    expect(screen.getByText('Bản ghi chuẩn hóa (MongoDB)')).toBeInTheDocument();
    expect(vi.mocked(management.getM04OutputPage)).toHaveBeenCalledWith('run-1', 'art-1', null, 25, false);
  });

  it('compares the raw M02 value with the normalized M04 value on the compare tab', async () => {
    vi.mocked(management.getLayer2Runs).mockResolvedValue({items: [run], next_cursor: null});
    vi.mocked(management.getLayer2RunOutputsByModule).mockResolvedValue({items: [artifact], next_cursor: null});
    vi.mocked(management.getLayer2RunAssets).mockResolvedValue({items: [asset], next_cursor: null});
    const base = output(0);
    const compared: M04Output = {
      ...base,
      source_available: true,
      source_document: {_id: 'raw-source-id', email: 'invalid-1038.test'},
      fields: [
        {...base.fields[0]!, source_present: true, source_type: 'STRING', source_value: ' qh-cust-0 ', change: 'TRANSFORMED'},
        {...base.fields[1]!, source_present: true, source_type: 'STRING', source_value: 'invalid-1038.test', change: 'INVALID'},
      ],
    };
    const page = (items: M04Output[], included: boolean): M04OutputPage => ({
      run_id: 'run-1', step_run_id: 'step-1', asset_id: 'asset-1', asset_display_name: 'channel_customers',
      source_display_name: 'Mongo', data_kind: 'MONGODB_DOCUMENTS', artifact_id: 'art-1', artifact_checksum: 'a'.repeat(64),
      batch_id: 'batch-1', output_kind: 'NORMALIZED_RECORD', output_count: 1, root_checksum: 'a'.repeat(64),
      position_start: 0, items, next_cursor: null, source_included: included, source_error: null,
    });
    vi.mocked(management.getM04OutputPage).mockImplementation(async (_run, _artifact, _cursor, _size, includeSource) =>
      includeSource ? page([compared], true) : page([base], false));
    const client = new QueryClient({defaultOptions: {queries: {retry: false}}});

    render(<AntApp><QueryClientProvider client={client}><MemoryRouter initialEntries={['/layer2/m04-outputs?run=run-1&artifact=art-1']}><Layer2M04OutputPage /></MemoryRouter></QueryClientProvider></AntApp>);
    fireEvent.click(await screen.findByText('So sánh trước / sau M04'));

    expect(await screen.findByText(' qh-cust-0 ', {normalizer: value => value})).toBeInTheDocument();
    expect(screen.getAllByText('invalid-1038.test').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Bị đánh không hợp lệ').length).toBeGreaterThan(0);
    expect(vi.mocked(management.getM04OutputPage)).toHaveBeenCalledWith('run-1', 'art-1', null, 25, true);
  });
});
