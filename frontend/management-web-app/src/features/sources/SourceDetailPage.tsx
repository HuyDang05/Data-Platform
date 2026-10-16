import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, Button, Card, Descriptions, Empty, Space, Table, Tabs, Tag, Typography} from 'antd';
import {useCallback, useState} from 'react';
import {useParams} from 'react-router-dom';
import {getSource, requestRun} from '../../api/management';
import {RunStatusPanel} from './RunStatusPanel';
export function SourceDetailPage(){
  const {sourceId=''}=useParams();const cache=useQueryClient();const [runId,setRunId]=useState<string>();
  const query=useQuery({queryKey:['source',sourceId],queryFn:()=>getSource(sourceId)});
  const command=useMutation({mutationFn:(kind:'validate'|'discover')=>requestRun(sourceId,kind),onSuccess:run=>setRunId(run.run_id)});
  const finished=useCallback(()=>{void cache.invalidateQueries({queryKey:['source',sourceId]});},[cache,sourceId]);
  if(query.isLoading)return <Card loading/>;if(query.isError||!query.data)return <Alert type="error" message="Không tải được nguồn" description={query.error?.message}/>;
  const source=query.data;const assets=source.assets??[];
  return <Space direction="vertical" size="large" style={{width:'100%'}}><div className="page-heading"><div><Typography.Title level={2}>{source.display_name}</Typography.Title><Typography.Text type="secondary">{source.source_key} · {source.connector_name}</Typography.Text></div><Space><Button disabled={!source.allowed_actions.includes('VALIDATE')} onClick={()=>command.mutate('validate')}>Validate</Button><Button type="primary" disabled={!source.allowed_actions.includes('DISCOVER')} onClick={()=>command.mutate('discover')}>Discover</Button></Space></div>{command.isError&&<Alert type="error" message="Không bắt đầu được run" description={command.error.message}/>} {runId&&<Card title="Tiến trình"><RunStatusPanel runId={runId} onFinished={finished}/></Card>}
  <Tabs items={[
    {key:'overview',label:'Tổng quan',children:<Descriptions bordered column={2}><Descriptions.Item label="Lifecycle"><Tag>{source.lifecycle}</Tag></Descriptions.Item><Descriptions.Item label="Owner">{source.technical_owner_id}</Descriptions.Item><Descriptions.Item label="Validation">{source.validation_state}</Descriptions.Item><Descriptions.Item label="Discovery">{source.discovery_state}</Descriptions.Item><Descriptions.Item label="Credential reference">{source.credential_ref}</Descriptions.Item><Descriptions.Item label="Cập nhật">{new Date(source.updated_at).toLocaleString('vi-VN')}</Descriptions.Item></Descriptions>},
    {key:'configs',label:'Phiên bản cấu hình',children:<pre>{JSON.stringify(source.configuration_versions??[],null,2)}</pre>},
    {key:'validation',label:'Validation',children:<Tag>{source.validation_state}</Tag>},{key:'discovery',label:'Discovery',children:<Tag>{source.discovery_state}</Tag>},
    {key:'assets',label:'Data model / Assets',children:assets.length?<Table rowKey={(row)=>String(row.file_id??row.collection??JSON.stringify(row))} dataSource={assets} pagination={false} columns={Object.keys(assets[0]??{}).slice(0,7).map(key=>({title:key,dataIndex:key,render:value=>typeof value==='object'?JSON.stringify(value):String(value??'—')}))}/>:<Empty description="Chưa discover metadata"/>},
    {key:'publication',label:'Publication',children:<Tag>{source.publication_state??'NOT_PUBLISHED'}</Tag>},{key:'activity',label:'Activity / Audit',children:<pre>{JSON.stringify(source.activity??[],null,2)}</pre>},
  ]}/></Space>;
}
