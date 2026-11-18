import {FileSearchOutlined, FilePdfOutlined, LinkOutlined, UserOutlined} from '@ant-design/icons';
import {useQuery} from '@tanstack/react-query';
import {Alert, Button, Card, Descriptions, Drawer, Empty, Input, List, Skeleton, Space, Tag, Typography} from 'antd';
import {useState} from 'react';
import {
  getDocumentProfile, getEntityProfile, searchSemanticProfiles,
  type DocumentProfile, type EntityProfile, type M06ArtifactItem, type ProfileDocument, type ProfileHit, type ProfileMention,
} from '../../../api/management';
import {documentInsight, entityInsight, type Insight} from './insights';
import {
  artifactQuote, artifactScalar, claimLabel, codeLabel, dispositionTag, documentTypeLabel, entityTypeLabel, fieldLabel, fieldValue,
  friendlyValue, processorLabel, relationLabel, semanticKeyLabel, topicLabel,
} from './shared';

export type ProfileTarget = {kind: 'ENTITY' | 'DOCUMENT'; id: string};

function Quote({text}: {text?: string}) {
  return text ? <Typography.Text type="secondary" italic>“{text}”</Typography.Text> : null;
}

function Verdict({item}: {item: M06ArtifactItem}) {
  return <Space size={4} wrap>{processorLabel(item.processors)}{dispositionTag(item)}</Space>;
}

function InsightBox({insight}: {insight: Insight}) {
  return <Alert
    type={insight.status === 'ATTENTION' ? 'warning' : 'success'}
    showIcon
    title={<Typography.Text strong>Kết luận tổng: {insight.headline}</Typography.Text>}
    description={<Space orientation="vertical" size={2}>
      {insight.points.map(point => <Typography.Text key={point}>• {point}</Typography.Text>)}
      {insight.pending > 0 && <Typography.Text type="secondary">{insight.pending} kết luận do model đề xuất đang chờ người duyệt, chưa được tính vào kết luận trên.</Typography.Text>}
    </Space>}
  />;
}

function Highlight({text, needle}: {text: string; needle: string | null}) {
  if (!needle || !text.includes(needle)) return <>{text}</>;
  const [before, ...rest] = text.split(needle);
  return <>{before}<Typography.Text mark strong>{needle}</Typography.Text>{rest.join(needle)}</>;
}

function MentionLine({mention, onOpen}: {mention: ProfileMention; onOpen: (target: ProfileTarget) => void}) {
  return <Space orientation="vertical" size={2} style={{width: '100%'}}>
    <Typography.Text>
      <Tag>Dòng {mention.line ?? '—'}</Tag>
      {mention.text ? <Highlight text={mention.text} needle={mention.identifier} /> : mention.identifier}
    </Typography.Text>
    <Space size={4} wrap>
      {mention.aliases.length > 0 && <Tag color="gold">Bí danh: {mention.aliases.join(', ')}</Tag>}
      {mention.via_entity && !mention.direct && <Typography.Text type="secondary">nối qua <Button type="link" size="small" style={{padding: 0}} onClick={() => onOpen({kind: 'ENTITY', id: mention.via_entity!.entity_id})}>{entityTypeLabel[mention.via_entity.entity_type] ?? mention.via_entity.entity_type} {mention.via_entity.title}</Button></Typography.Text>}
      {(mention.linked ?? []).map(entity => <Button key={entity.entity_id} size="small" icon={<LinkOutlined />} onClick={() => onOpen({kind: 'ENTITY', id: entity.entity_id})}>{entityTypeLabel[entity.entity_type] ?? entity.entity_type} {entity.title}</Button>)}
      {mention.linked && mention.linked.length === 0 && <Tag>Chưa nối được thực thể</Tag>}
    </Space>
  </Space>;
}

export function DocumentBlock({document, onOpen, mentions}: {document: ProfileDocument; onOpen: (target: ProfileTarget) => void; mentions?: ProfileMention[]}) {
  const type = document.document_type;
  const lines = mentions ?? document.mentions ?? [];
  return <Card size="small" title={<Space><FilePdfOutlined /><Button type="link" style={{padding: 0}} onClick={() => onOpen({kind: 'DOCUMENT', id: document.asset_id})}>{document.document_name}</Button></Space>}
    extra={<Space size={4}><Tag color="green">{document.accepted} chấp nhận</Tag>{document.review_required > 0 && <Tag color="orange">{document.review_required} chờ duyệt</Tag>}</Space>}>
    {document.artifacts === 0 && <Typography.Text type="secondary">Chưa có kết quả M06 cho tài liệu này (chạy lại M06 để bổ sung).</Typography.Text>}
    <Descriptions size="small" column={1} items={[
      ...(type ? [{key: 'type', label: 'Loại tài liệu', children: <Space wrap><Tag color="blue">{codeLabel(documentTypeLabel, artifactScalar(type))}</Tag><Verdict item={type} /></Space>}] : []),
      ...(document.topics.length ? [{key: 'topics', label: 'Chủ đề', children: <Space orientation="vertical" size={6} style={{width: '100%'}}>
        {document.topics.map(item => <Space key={item.artifact_id} orientation="vertical" size={0}>
          <Space wrap><Tag color="geekblue">{codeLabel(topicLabel, artifactScalar(item))}</Tag><Verdict item={item} /></Space>
          <Quote text={artifactQuote(item)} />
        </Space>)}
      </Space>}] : []),
      ...(document.claims.length ? [{key: 'claims', label: 'Nhận định', children: <Space orientation="vertical" size={6} style={{width: '100%'}}>
        {document.claims.map(item => {
          const negative = item.details.polarity === 'NEGATIVE';
          const predicate = item.details.predicate ?? '';
          const label = claimLabel[predicate] ?? predicate;
          return <Space key={item.artifact_id} orientation="vertical" size={0}>
            <Space wrap><Typography.Text strong>{negative ? `KHÔNG – ${label}` : label}</Typography.Text>{item.details.modality === 'ALLEGATION' && <Tag>cáo buộc</Tag>}<Verdict item={item} /></Space>
            <Quote text={artifactQuote(item)} />
          </Space>;
        })}
      </Space>}] : []),
      ...(document.summary ? [{key: 'summary', label: 'Tóm tắt', children: <Space orientation="vertical" size={2}>
        <Typography.Paragraph style={{marginBottom: 0}}>{artifactScalar(document.summary)}</Typography.Paragraph>
        <Verdict item={document.summary} />
      </Space>}] : []),
      ...(lines.length ? [{key: 'mentions', label: `Mã được nhắc (${lines.length})`, children: <Space orientation="vertical" size={8} style={{width: '100%'}}>
        {lines.map((mention, index) => <MentionLine key={`${mention.identifier}-${mention.line}-${index}`} mention={mention} onOpen={onOpen} />)}
      </Space>}] : []),
    ]} />
  </Card>;
}

function FactList({facts}: {facts: M06ArtifactItem[]}) {
  if (!facts.length) return <Typography.Text type="secondary">—</Typography.Text>;
  return <Space orientation="vertical" size={4} style={{width: '100%'}}>
    {facts.map(item => <Space key={item.artifact_id} wrap>
      <Typography.Text>{semanticKeyLabel[item.semantic_key] ?? item.semantic_key}:</Typography.Text>
      {friendlyValue(item)}
      <Verdict item={item} />
    </Space>)}
  </Space>;
}

function EntityView({profile, onOpen}: {profile: EntityProfile; onOpen: (target: ProfileTarget) => void}) {
  const entity = profile.entity;
  return <Space orientation="vertical" size={16} style={{width: '100%'}}>
    <InsightBox insight={entityInsight(profile)} />
    <Card size="small" title={<Space><UserOutlined /><span>{`${entityTypeLabel[entity.entity_type] ?? entity.entity_type}: ${entity.title}`}</span></Space>} extra={<Space size={4}>{entity.sources.map(source => <Tag key={source}>{source}</Tag>)}</Space>}>
      <Descriptions size="small" column={{xs: 1, md: 2}} items={(entity.golden ?? []).filter(item => item.value).map(item => ({key: item.role, label: codeLabel(fieldLabel, item.role), children: fieldValue(item.role, item.value)}))} />
    </Card>
    <Card size="small" title="Giá trị M06 làm giàu cho thực thể này"><FactList facts={profile.facts} /></Card>
    <Card size="small" title={`Quan hệ (${profile.related.length})`}>
      {profile.related.length === 0 ? <Typography.Text type="secondary">Không có quan hệ.</Typography.Text> : <List size="small" dataSource={profile.related} renderItem={item => <List.Item>
        <Space orientation="vertical" size={2} style={{width: '100%'}}>
          <Space wrap>
            <Tag color="geekblue">{relationLabel[item.relation_type]?.[item.direction as 'IN' | 'OUT'] ?? item.relation_type}</Tag>
            <Button type="link" style={{padding: 0}} onClick={() => onOpen({kind: 'ENTITY', id: item.entity.entity_id})}>{entityTypeLabel[item.entity.entity_type] ?? item.entity.entity_type} {item.entity.title}</Button>
            {item.relation_artifact && <Verdict item={item.relation_artifact} />}
          </Space>
          {item.facts.length > 0 && <FactList facts={item.facts} />}
        </Space>
      </List.Item>} />}
    </Card>
    <Card size="small" title={`Tài liệu liên quan (${profile.documents.length})`}>
      {profile.documents.length === 0
        ? <Typography.Text type="secondary">Không tài liệu nào nhắc tới thực thể này hoặc đơn/ticket của nó.</Typography.Text>
        : <Space orientation="vertical" size={12} style={{width: '100%'}}>{profile.documents.map(document => <DocumentBlock key={document.asset_id} document={document} onOpen={onOpen} />)}</Space>}
    </Card>
  </Space>;
}

function DocumentView({profile, onOpen}: {profile: DocumentProfile; onOpen: (target: ProfileTarget) => void}) {
  return <Space orientation="vertical" size={16} style={{width: '100%'}}>
    <InsightBox insight={documentInsight(profile)} />
    <DocumentBlock document={profile.document} mentions={profile.mentions} onOpen={onOpen} />
  </Space>;
}

export function ProfileDrawer({target, onClose, onOpen}: {target: ProfileTarget | null; onClose: () => void; onOpen: (target: ProfileTarget) => void}) {
  const query = useQuery<EntityProfile | DocumentProfile>({
    queryKey: ['layer2', 'm06', 'profile', target?.kind, target?.id],
    enabled: target !== null,
    queryFn: () => (target!.kind === 'ENTITY' ? getEntityProfile(target!.id) : getDocumentProfile(target!.id)),
  });
  return <Drawer open={target !== null} onClose={onClose} size="large" title="Hồ sơ đã làm giàu" destroyOnHidden>
    {query.isLoading && <Skeleton active />}
    {query.error && <Alert type="error" showIcon title="Không đọc được hồ sơ" description={(query.error as Error).message} />}
    {query.data?.kind === 'ENTITY' && <EntityView profile={query.data} onOpen={onOpen} />}
    {query.data?.kind === 'DOCUMENT' && <DocumentView profile={query.data} onOpen={onOpen} />}
  </Drawer>;
}

export function ProfileSearchCard({onOpen}: {onOpen: (target: ProfileTarget) => void}) {
  const [term, setTerm] = useState('');
  const query = useQuery({
    queryKey: ['layer2', 'm06', 'profile-search', term],
    enabled: term.trim().length >= 2,
    queryFn: () => searchSemanticProfiles(term.trim()),
  });
  return <Card title={<Space><FileSearchOutlined />Hồ sơ đã làm giàu</Space>}>
    <Typography.Paragraph>Gõ mã khách hàng, mã đơn, mã ticket, tên khách hoặc tên file PDF để xem mọi thứ M05 và M06 biết về đối tượng đó ở một chỗ: thuộc tính, quan hệ, tài liệu nhắc tới, chủ đề, nhận định, tóm tắt, kèm trích dẫn và nguồn (luật hay model).</Typography.Paragraph>
    <Input.Search allowClear placeholder="VD: QH-CUST-000097, QH-ORD-0000097, QH-DOC-0107" aria-label="Tìm hồ sơ" onSearch={value => setTerm(value)} enterButton="Tìm" />
    {query.data && !query.data.explorer_ready && <Alert type="info" showIcon style={{marginTop: 12}} title="Chỉ mục thực thể M05 đang được dựng" description="Tìm theo tên file vẫn dùng được; tìm khách/đơn/ticket sẽ có sau ít phút." />}
    {query.error && <Alert type="error" showIcon style={{marginTop: 12}} title="Không tìm được" description={(query.error as Error).message} />}
    {term.trim().length >= 2 && <List<ProfileHit> style={{marginTop: 12}} size="small" loading={query.isLoading} dataSource={query.data?.items ?? []}
      locale={{emptyText: <Empty description="Không có kết quả" />}}
      renderItem={hit => <List.Item actions={[<Button key="open" size="small" onClick={() => onOpen({kind: hit.kind, id: hit.id})}>Xem hồ sơ</Button>]}>
        <Space>
          {hit.kind === 'DOCUMENT' ? <FilePdfOutlined /> : <UserOutlined />}
          <Typography.Text strong>{hit.title}</Typography.Text>
          <Tag>{hit.kind === 'DOCUMENT' ? 'Tài liệu' : entityTypeLabel[hit.entity_type ?? ''] ?? hit.entity_type}</Tag>
          {hit.subtitle && hit.kind === 'ENTITY' && <Typography.Text type="secondary">{hit.subtitle}</Typography.Text>}
        </Space>
      </List.Item>} />}
  </Card>;
}
