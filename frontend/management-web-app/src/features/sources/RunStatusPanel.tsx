import {useQuery} from '@tanstack/react-query';
import {Alert, Progress, Space, Tag, Typography} from 'antd';
import {useEffect} from 'react';
import {getRun} from '../../api/management';
export function RunStatusPanel({runId,onFinished}:{runId:string;onFinished:()=>void}) {
  const query=useQuery({queryKey:['run',runId],queryFn:()=>getRun(runId),refetchInterval:({state})=>state.data&&['SUCCEEDED','FAILED','CANCELLED','PARTIAL','EXPIRED'].includes(state.data.state)?false:1000});
  const terminal=Boolean(query.data&&['SUCCEEDED','FAILED','CANCELLED','PARTIAL','EXPIRED'].includes(query.data.state));
  useEffect(()=>{if(terminal) onFinished();},[terminal,onFinished]);
  if(query.isError)return <Alert type="error" title="Không đọc được trạng thái run" description={query.error.message}/>;
  if(!query.data)return <Progress percent={0} status="active"/>; const run=query.data;
  return <Space orientation="vertical" style={{width:'100%'}}><Space><Tag color={run.state==='SUCCEEDED'?'green':'blue'}>{run.state}</Tag><Typography.Text>{run.current_step}</Typography.Text></Space><Progress percent={run.progress}/><Typography.Text type="secondary">Correlation ID: {run.correlation_id} · Cập nhật: {new Date(run.updated_at).toLocaleString('vi-VN')}</Typography.Text></Space>;
}
