import {DatabaseOutlined, FileOutlined, FolderOpenOutlined, KeyOutlined, TableOutlined} from '@ant-design/icons';
import {Alert, Card, Descriptions, Empty, Input, Select, Space, Tag, Tree, Typography} from 'antd';
import {useMemo, useState} from 'react';
import type {Asset} from '../operations/model';

type TreeNode = {key: string; title: React.ReactNode; children?: TreeNode[]};
const colors: Record<Asset['eligibility_state'], string> = {ELIGIBLE: 'green', NEEDS_REVIEW: 'gold', OUT_OF_SCOPE: 'default'};

function icon(kind: string) {
  if (kind === 'DRIVE' || kind === 'DATABASE') return <DatabaseOutlined />;
  if (kind === 'ROOT' || kind === 'FOLDER') return <FolderOpenOutlined />;
  if (kind === 'COLLECTION') return <TableOutlined />;
  if (kind === 'INDEX') return <KeyOutlined />;
  return <FileOutlined />;
}

function label(kind: string, identity: string, asset?: Asset) {
  const value = String(asset?.technical_metadata.name ?? asset?.technical_metadata.collection ?? identity.split('/').at(-1) ?? identity);
  return <Space size="small">{icon(kind)}<span>{value}</span><Tag>{kind}</Tag>{asset && <Tag color={colors[asset.eligibility_state]}>{asset.eligibility_state}</Tag>}</Space>;
}

export function buildAssetTree(assets: Asset[]): TreeNode[] {
  const roots: TreeNode[] = [];
  const nodes = new Map<string, TreeNode>();
  for (const asset of assets) {
    let siblings = roots;
    for (const entry of asset.hierarchy) {
      const kind = String(entry.kind ?? 'NODE');
      const identity = String(entry.identity ?? '');
      const key = `${kind}:${identity}`;
      let node = nodes.get(key);
      if (!node) {
        node = {key, title: label(kind, identity, identity === asset.identity && kind === asset.kind ? asset : undefined), children: []};
        nodes.set(key, node);
        siblings.push(node);
      }
      siblings = node.children ?? (node.children = []);
    }
  }
  return roots;
}

function Metadata({asset, drive}: {asset: Asset; drive: boolean}) {
  const data = asset.technical_metadata;
  if (drive) return <Descriptions bordered column={2} size="small">
    <Descriptions.Item label="Tên">{String(data.name ?? '—')}</Descriptions.Item><Descriptions.Item label="MIME">{String(data.mime_type ?? '—')}</Descriptions.Item>
    <Descriptions.Item label="Đường dẫn hiển thị">{String(data.path ?? '—')}</Descriptions.Item><Descriptions.Item label="Kích thước">{data.size == null ? '—' : String(data.size)}</Descriptions.Item>
    <Descriptions.Item label="File ID">{String(data.file_id ?? '—')}</Descriptions.Item><Descriptions.Item label="Drive ID">{String(data.drive_id ?? '—')}</Descriptions.Item>
    <Descriptions.Item label="Tạo lúc">{String(data.created_at ?? '—')}</Descriptions.Item><Descriptions.Item label="Sửa lúc">{String(data.modified_at ?? '—')}</Descriptions.Item>
  </Descriptions>;
  return <Descriptions bordered column={2} size="small">
    <Descriptions.Item label="Database">{String(data.database ?? asset.hierarchy[0]?.identity ?? '—')}</Descriptions.Item><Descriptions.Item label="Collection">{String(data.collection ?? '—')}</Descriptions.Item>
    <Descriptions.Item label="Loại node">{asset.kind}</Descriptions.Item><Descriptions.Item label="Observation">{String(data.observation_level ?? '—')}</Descriptions.Item>
    <Descriptions.Item label="Declared validator" span={2}><pre>{JSON.stringify(data.observed_schema ?? null, null, 2)}</pre></Descriptions.Item>
    <Descriptions.Item label="Index keys" span={2}><pre>{JSON.stringify(data.keys ?? null, null, 2)}</pre></Descriptions.Item>
  </Descriptions>;
}

export function ConnectorAssetExplorer({connectorKey, assets}: {connectorKey: string; assets: Asset[]}) {
  const [search, setSearch] = useState(''); const [mime, setMime] = useState<string>();
  const [eligibility, setEligibility] = useState<Asset['eligibility_state']>(); const [folder, setFolder] = useState<string>();
  const [review, setReview] = useState<string>(); const [selected, setSelected] = useState<string>();
  const drive = connectorKey === 'google-drive';
  const mimeOptions = useMemo(() => [...new Set(assets.map(item => item.technical_metadata.mime_type).filter((item): item is string => typeof item === 'string' && !!item))].sort().map(value => ({value, label: value})), [assets]);
  const folderOptions = useMemo(() => [...new Set(assets.flatMap(item => item.hierarchy.filter(entry => ['ROOT','FOLDER'].includes(String(entry.kind))).map(entry => String(entry.identity))))].sort().map(value => ({value, label: value})), [assets]);
  const filtered = useMemo(() => assets.filter(asset => {
    const name = String(asset.technical_metadata.name ?? asset.technical_metadata.collection ?? asset.identity).toLocaleLowerCase();
    const reviewState = asset.eligibility_state === 'NEEDS_REVIEW' ? 'PENDING_REVIEW' : 'REVIEW_NOT_REQUIRED';
    return (!search || name.includes(search.toLocaleLowerCase())) && (!mime || asset.technical_metadata.mime_type === mime)
      && (!eligibility || asset.eligibility_state === eligibility) && (!folder || asset.hierarchy.some(entry => entry.identity === folder))
      && (!review || reviewState === review);
  }), [assets, eligibility, folder, mime, review, search]);
  const selectedAsset = assets.find(asset => `${asset.kind}:${asset.identity}` === selected);
  if (!['google-drive', 'mongodb'].includes(connectorKey)) return <Alert type="warning" title="Data model chưa khả dụng" description="Connector này chưa có trình xem Layer 1." />;
  if (!assets.length) return <Empty description="Chưa có candidate metadata. Hãy chạy discovery bằng hành động rõ ràng ở phía trên." />;
  return <Space orientation="vertical" size="middle" style={{width: '100%'}}>
    <Alert type="info" showIcon title={drive ? 'Google Drive metadata tree' : 'MongoDB technical model'} description="Layer 1 chỉ hiển thị metadata kỹ thuật; không tải hoặc xem trước content/document." />
    <div className="asset-filter-grid"><Input allowClear aria-label="Tìm asset theo tên" placeholder="Tìm theo tên" value={search} onChange={event => setSearch(event.target.value)} />
      {drive && <Select allowClear aria-label="Lọc MIME" placeholder="MIME" options={mimeOptions} value={mime} onChange={setMime} />}
      <Select allowClear aria-label="Lọc eligibility" placeholder="Eligibility" options={['ELIGIBLE','NEEDS_REVIEW','OUT_OF_SCOPE'].map(value => ({value, label: value}))} value={eligibility} onChange={setEligibility} />
      {drive && <Select allowClear aria-label="Lọc folder" placeholder="Folder" options={folderOptions} value={folder} onChange={setFolder} />}
      <Select allowClear aria-label="Lọc trạng thái review" placeholder="Review" options={[{value:'PENDING_REVIEW',label:'Cần review'},{value:'REVIEW_NOT_REQUIRED',label:'Không cần review'}]} value={review} onChange={setReview} /></div>
    <Typography.Text type="secondary">{filtered.length} node phù hợp</Typography.Text>
    {filtered.length ? <Tree showLine blockNode defaultExpandAll treeData={buildAssetTree(filtered)} selectedKeys={selected ? [selected] : []} onSelect={keys => setSelected(String(keys[0] ?? ''))} /> : <Empty description="Không có node phù hợp bộ lọc" />}
    {selectedAsset && <Card title="Chi tiết asset" data-testid="asset-detail"><Descriptions bordered column={2} size="small">
      <Descriptions.Item label="Stable identity" span={2}>{selectedAsset.identity}</Descriptions.Item><Descriptions.Item label="Eligibility"><Tag color={colors[selectedAsset.eligibility_state]}>{selectedAsset.eligibility_state}</Tag></Descriptions.Item>
      <Descriptions.Item label="Fact origin">{selectedAsset.fact_origin}</Descriptions.Item><Descriptions.Item label="Lý do" span={2}>{selectedAsset.eligibility_reason}</Descriptions.Item>
      <Descriptions.Item label="Policy">{selectedAsset.policy_version}</Descriptions.Item><Descriptions.Item label="Candidate version">{selectedAsset.candidate_version}</Descriptions.Item>
      <Descriptions.Item label="Checksum" span={2}>{selectedAsset.candidate_checksum}</Descriptions.Item><Descriptions.Item label="Discovery run" span={2}>{String(selectedAsset.provenance.discovery_run_id ?? '—')}</Descriptions.Item>
    </Descriptions><Typography.Title level={5}>Technical metadata</Typography.Title><Metadata asset={selectedAsset} drive={drive} /></Card>}
  </Space>;
}
