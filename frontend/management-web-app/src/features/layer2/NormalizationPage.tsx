import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, App, Button, Card, Input, Space, Table, Tabs, Tag, Typography} from 'antd';
import {useState} from 'react';
import {
  activateNormalizationPolicy, createNormalizationAssignment, createNormalizationPolicy,
  decideSchemaBaseline, getNormalizationAssignments, getNormalizationDuplicateGroups,
  getNormalizationObservations, getNormalizationPolicies, getSchemaBaselines,
} from '../../api/management';
import type {NormalizationAssignment, NormalizationPolicy, SchemaBaseline} from './model';

const policyTemplate = JSON.stringify({kind: 'NORMALIZATION', change_reason: 'Describe the governed change', policy: {}}, null, 2);
const assignmentTemplate = JSON.stringify({
  workflow_policy_id: 'default-processing-policy', workflow_policy_version: '1.0',
  source_id: '*', asset_id: '*', input_kind: 'RAW_ENVELOPE_BATCH',
  normalization_policy_id: '', normalization_policy_version: '', mapping_policy_id: '', mapping_policy_version: '',
}, null, 2);

export function Layer2NormalizationPage() {
  const cache = useQueryClient();
  const {message} = App.useApp();
  const policies = useQuery({queryKey: ['layer2', 'normalization', 'policies'], queryFn: getNormalizationPolicies});
  const assignments = useQuery({queryKey: ['layer2', 'normalization', 'assignments'], queryFn: getNormalizationAssignments});
  const baselines = useQuery({queryKey: ['layer2', 'normalization', 'baselines'], queryFn: getSchemaBaselines});
  const observations = useQuery({queryKey: ['layer2', 'normalization', 'observations'], queryFn: getNormalizationObservations});
  const duplicateGroups = useQuery({queryKey: ['layer2', 'normalization', 'duplicates'], queryFn: getNormalizationDuplicateGroups});
  const [policyJson, setPolicyJson] = useState(policyTemplate);
  const [assignmentJson, setAssignmentJson] = useState(assignmentTemplate);
  const refresh = () => cache.invalidateQueries({queryKey: ['layer2', 'normalization']});
  const activate = useMutation({mutationFn: ({kind, id, version}: {kind: string; id: string; version: string}) => activateNormalizationPolicy(kind, id, version), onSuccess: () => {void message.success('Policy version activated'); void refresh();}});
  const decide = useMutation({mutationFn: ({id, action}: {id: string; action: 'accept' | 'reject'}) => decideSchemaBaseline(id, action), onSuccess: () => {void message.success('Baseline decision recorded'); void refresh();}});
  const createPolicy = useMutation({mutationFn: () => createNormalizationPolicy(JSON.parse(policyJson) as {kind: string; policy: Record<string, unknown>; change_reason: string}), onSuccess: () => {void message.success('Immutable draft created'); void refresh();}});
  const createAssignment = useMutation({mutationFn: () => createNormalizationAssignment(JSON.parse(assignmentJson) as Record<string, string>), onSuccess: () => {void message.success('Assignment created'); void refresh();}});
  const error = policies.error ?? assignments.error ?? baselines.error ?? observations.error ?? duplicateGroups.error ?? activate.error ?? decide.error ?? createPolicy.error ?? createAssignment.error;
  const policyColumns = [
    {title: 'Policy version', dataIndex: 'identity'}, {title: 'Kind', dataIndex: 'kind'},
    {title: 'State', dataIndex: 'state', render: (value: string) => <Tag color={value === 'ACTIVE' ? 'green' : 'gold'}>{value}</Tag>},
    {title: 'Checksum', dataIndex: 'checksum', render: (value: string) => <Typography.Text code>{value.slice(0, 16)}</Typography.Text>},
    {title: 'Action', render: (_: unknown, row: NormalizationPolicy) => row.state === 'DRAFT' ? <Button loading={activate.isPending} onClick={() => {const parts = row.identity.split(':'); activate.mutate({kind: row.kind, id: parts[1] ?? '', version: parts[2] ?? ''});}}>Activate</Button> : null},
  ];
  const assignmentColumns = [
    {title: 'Workflow policy', render: (_: unknown, row: NormalizationAssignment) => `${row.workflow_policy_id}@${row.workflow_policy_version}`},
    {title: 'Scope', render: (_: unknown, row: NormalizationAssignment) => `${row.source_id} / ${row.asset_id}`},
    {title: 'Input kind', dataIndex: 'input_kind'},
    {title: 'Normalization', render: (_: unknown, row: NormalizationAssignment) => `${row.normalization_policy_id}@${row.normalization_policy_version}`},
    {title: 'Mapping', render: (_: unknown, row: NormalizationAssignment) => `${row.mapping_policy_id}@${row.mapping_policy_version}`},
  ];
  const baselineColumns = [
    {title: 'Baseline', dataIndex: 'baseline_id'}, {title: 'State', dataIndex: 'state'},
    {title: 'Checksum', dataIndex: 'checksum', render: (value: string) => <Typography.Text code>{value.slice(0, 16)}</Typography.Text>},
    {title: 'Decision', render: (_: unknown, row: SchemaBaseline) => row.candidate && row.state === 'CANDIDATE' ? <Space><Button type="primary" onClick={() => decide.mutate({id: row.baseline_id, action: 'accept'})}>Accept</Button><Button danger onClick={() => decide.mutate({id: row.baseline_id, action: 'reject'})}>Reject</Button></Space> : <Tag>{row.state}</Tag>},
  ];
  return <div className="page-stack layer2-page">
    <div className="page-heading"><div><Typography.Text className="eyebrow">LAYER 2 · M04 GOVERNANCE</Typography.Text><Typography.Title level={1}>Cleaning & normalization</Typography.Title><Typography.Paragraph>Manage immutable policy versions, deterministic assignments, and reviewed schema baselines.</Typography.Paragraph></div></div>
    {error && <Alert type="error" showIcon title="Normalization management request failed" description={(error as Error).message} />}
    <Tabs items={[
      {key: 'policies', label: 'Policy versions', children: <Space orientation="vertical" size="large" style={{width: '100%'}}><Table rowKey="identity" loading={policies.isLoading} dataSource={policies.data?.items ?? []} columns={policyColumns} scroll={{x: 900}} /><Card title="Create immutable draft"><Input.TextArea rows={12} value={policyJson} onChange={event => setPolicyJson(event.target.value)} aria-label="Policy draft JSON" /><Button type="primary" loading={createPolicy.isPending} onClick={() => createPolicy.mutate()} style={{marginTop: 12}}>Validate and create draft</Button></Card></Space>},
      {key: 'assignments', label: 'Assignments', children: <Space orientation="vertical" size="large" style={{width: '100%'}}><Table rowKey="assignment_id" loading={assignments.isLoading} dataSource={assignments.data?.items ?? []} columns={assignmentColumns} scroll={{x: 1000}} /><Card title="Create scoped assignment"><Input.TextArea rows={12} value={assignmentJson} onChange={event => setAssignmentJson(event.target.value)} aria-label="Assignment JSON" /><Button type="primary" loading={createAssignment.isPending} onClick={() => createAssignment.mutate()} style={{marginTop: 12}}>Create assignment</Button></Card></Space>},
      {key: 'baselines', label: 'Schema baselines', children: <Table rowKey="baseline_id" loading={baselines.isLoading} dataSource={baselines.data?.items ?? []} columns={baselineColumns} scroll={{x: 850}} />},
      {key: 'observations', label: 'Observations', children: <Table rowKey="observation_id" loading={observations.isLoading} dataSource={observations.data?.items ?? []} columns={[{title: 'Code', dataIndex: 'code'}, {title: 'Severity', dataIndex: 'severity'}, {title: 'Source path', dataIndex: 'source_path'}, {title: 'Affected', dataIndex: 'affected_count'}, {title: 'Review', dataIndex: 'review_required', render: value => <Tag color={value ? 'gold' : 'default'}>{value ? 'Required' : 'No'}</Tag>}, {title: 'Evidence checksum', dataIndex: 'evidence_checksum', render: value => <Typography.Text code>{String(value).slice(0, 16)}</Typography.Text>}]} scroll={{x: 950}} />},
      {key: 'duplicates', label: 'Duplicate candidates', children: <Table rowKey="group_id" loading={duplicateGroups.isLoading} dataSource={duplicateGroups.data?.items ?? []} columns={[{title: 'Group ID', dataIndex: 'group_id', render: value => <Typography.Text code>{String(value).slice(0, 16)}</Typography.Text>}, {title: 'State', dataIndex: 'state'}, {title: 'Members', dataIndex: 'member_count'}, {title: 'Checksum', dataIndex: 'checksum', render: value => <Typography.Text code>{String(value).slice(0, 16)}</Typography.Text>}]} />},
    ]} />
  </div>;
}
