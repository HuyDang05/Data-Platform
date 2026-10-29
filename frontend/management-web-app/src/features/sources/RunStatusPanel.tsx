import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Alert, Button, Progress, Space, Tag, Typography} from 'antd';
import {useEffect} from 'react';
import {cancelRun, getRun, retryRun} from '../../api/management';
import {layer2ReasonMessage} from './layer2Reasons';

const terminalStates = ['SUCCEEDED', 'FAILED', 'CANCELLED', 'PARTIAL', 'EXPIRED'];

export function RunStatusPanel({runId,onFinished}:{runId:string;onFinished:()=>void}) {
  const client = useQueryClient();
  const query = useQuery({queryKey:['run',runId],queryFn:()=>getRun(runId),refetchInterval:({state})=>state.data&&terminalStates.includes(state.data.state)?false:1000});
  const command = useMutation({mutationFn:(action:'CANCEL'|'RETRY')=>action==='CANCEL'?cancelRun(runId):retryRun(runId),onSuccess:async()=>{await client.invalidateQueries({queryKey:['run',runId]});}});
  const terminal=Boolean(query.data&&terminalStates.includes(query.data.state));
  useEffect(()=>{if(terminal) onFinished();},[terminal,onFinished]);
  if(query.isError)return <Alert type="error" title="Không đọc được trạng thái run" description={query.error.message}/>;
  if(!query.data)return <Progress percent={0} status="active"/>;
  const run=query.data;
  const reasonCode=(run as typeof run & {reason_code?: string}).reason_code;
  const reasonMessage=layer2ReasonMessage(reasonCode);
  return <Space orientation="vertical" style={{width:'100%'}}>
    <Space><Tag color={run.state==='SUCCEEDED'?'green':'blue'}>{run.state}</Tag><Typography.Text>{run.current_step}</Typography.Text></Space>
    <Progress percent={run.progress}/>
    {reasonMessage&&<Alert type="warning" title={reasonMessage} description={reasonCode}/>}
    <Typography.Text type="secondary">Correlation ID: {run.correlation_id} · Cập nhật: {new Date(run.updated_at).toLocaleString('vi-VN')}</Typography.Text>
    <Space><Button danger disabled={!run.allowed_actions.includes('CANCEL')} onClick={()=>command.mutate('CANCEL')}>Cancel</Button><Button disabled={!run.allowed_actions.includes('RETRY')} onClick={()=>command.mutate('RETRY')}>Retry</Button></Space>
    {command.isError&&<Alert type="error" title="Run command thất bại" description={command.error.message}/>} 
  </Space>;
}
