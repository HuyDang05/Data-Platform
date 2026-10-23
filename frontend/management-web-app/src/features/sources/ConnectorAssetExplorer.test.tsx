import {fireEvent, render, screen} from '@testing-library/react';
import {describe, expect, it} from 'vitest';
import type {Asset} from '../operations/model';
import {ConnectorAssetExplorer} from './ConnectorAssetExplorer';

function asset(overrides: Partial<Asset>): Asset {
  return {
    asset_id: 'asset-1', source_id: 'source-1', kind: 'FILE', identity: 'gdrive://drive/file-1', parent: 'gdrive://drive/folder-1',
    hierarchy: [{kind:'DRIVE',identity:'gdrive://drive'},{kind:'ROOT',identity:'gdrive://drive/root'},{kind:'FOLDER',identity:'gdrive://drive/folder-1'},{kind:'FILE',identity:'gdrive://drive/file-1'}],
    technical_metadata: {name:'Quarterly report.pdf',mime_type:'application/pdf',file_id:'file-1',drive_id:'drive'},
    eligibility_state: 'ELIGIBLE', eligibility_reason: 'MIME_ALLOWED_FOR_LAYER2_HANDOFF', fact_origin: 'DISCOVERED', provenance: {discovery_run_id:'run-1'},
    publishable_asset: true, candidate_id:'candidate-1',candidate_checksum:'a'.repeat(64),candidate_version:'INITIAL',candidate_created_at:'2026-10-23T00:00:00Z',policy_version:'asset-eligibility-v1',
    ...overrides,
  };
}

describe('ConnectorAssetExplorer', () => {
  it('renders a Drive tree, filters by name, and exposes provenance details without content preview', () => {
    const values = [
      asset({}),
      asset({asset_id:'asset-2',identity:'gdrive://drive/file-2',hierarchy:[{kind:'DRIVE',identity:'gdrive://drive'},{kind:'ROOT',identity:'gdrive://drive/root'},{kind:'FOLDER',identity:'gdrive://drive/folder-1'},{kind:'FILE',identity:'gdrive://drive/file-2'}],technical_metadata:{name:'mystery.bin',mime_type:'application/x-unknown'},eligibility_state:'NEEDS_REVIEW',eligibility_reason:'MIME_TYPE_UNRECOGNIZED',publishable_asset:false}),
      asset({asset_id:'asset-3',identity:'gdrive://drive/file-3',hierarchy:[{kind:'DRIVE',identity:'gdrive://drive'},{kind:'ROOT',identity:'gdrive://drive/root'},{kind:'FOLDER',identity:'gdrive://drive/folder-1'},{kind:'FILE',identity:'gdrive://drive/file-3'}],technical_metadata:{name:'photo.png',mime_type:'image/png'},eligibility_state:'OUT_OF_SCOPE',eligibility_reason:'IMAGE_REQUIRES_LAYER2_OCR_CONTRACT',publishable_asset:false}),
    ];
    render(<ConnectorAssetExplorer connectorKey="google-drive" assets={values} />);
    expect(screen.getByText('Google Drive metadata tree')).toBeInTheDocument();
    expect(screen.getByText('3 node phù hợp')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Tìm asset theo tên'), {target:{value:'mystery'}});
    expect(screen.getByText('1 node phù hợp')).toBeInTheDocument();
    fireEvent.click(screen.getByText('mystery.bin'));
    expect(screen.getByTestId('asset-detail')).toHaveTextContent('MIME_TYPE_UNRECOGNIZED');
    expect(screen.getByTestId('asset-detail')).toHaveTextContent('run-1');
    expect(screen.queryByText(/content preview/i)).not.toBeInTheDocument();
  });

  it('renders MongoDB database, collection and index technical nodes only', () => {
    const collection = asset({kind:'COLLECTION',identity:'sales.orders',parent:'sales',hierarchy:[{kind:'DATABASE',identity:'sales'},{kind:'COLLECTION',identity:'sales.orders'}],technical_metadata:{database:'sales',collection:'orders',observation_level:'DECLARED_VALIDATOR',observed_schema:{required:['id']}},eligibility_reason:'MONGODB_COLLECTION_HANDOFF_READY'});
    const index = asset({asset_id:'index-1',kind:'INDEX',identity:'sales.orders.id_1',parent:'sales.orders',hierarchy:[{kind:'DATABASE',identity:'sales'},{kind:'COLLECTION',identity:'sales.orders'},{kind:'INDEX',identity:'sales.orders.id_1'}],technical_metadata:{keys:{id:1}},eligibility_state:'OUT_OF_SCOPE',eligibility_reason:'MONGODB_TECHNICAL_NODE_NOT_PUBLISHABLE',publishable_asset:false});
    render(<ConnectorAssetExplorer connectorKey="mongodb" assets={[collection,index]} />);
    expect(screen.getByText('MongoDB technical model')).toBeInTheDocument();
    expect(screen.getByText('DATABASE')).toBeInTheDocument();
    expect(screen.getAllByText('COLLECTION').length).toBeGreaterThan(0);
    expect(screen.getByText('INDEX')).toBeInTheDocument();
    expect(screen.queryByText(/sample document/i)).not.toBeInTheDocument();
  });

  it('shows honest empty and unavailable states', () => {
    const {rerender} = render(<ConnectorAssetExplorer connectorKey="mongodb" assets={[]} />);
    expect(screen.getByText(/Chưa có candidate metadata/)).toBeInTheDocument();
    rerender(<ConnectorAssetExplorer connectorKey="unsupported" assets={[asset({})]} />);
    expect(screen.getByText('Data model chưa khả dụng')).toBeInTheDocument();
  });
});
