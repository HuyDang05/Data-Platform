import {zodResolver} from '@hookform/resolvers/zod';
import {useMutation, useQuery} from '@tanstack/react-query';
import {Alert, Button, Card, Descriptions, Form, Input, Result, Select, Space, Steps, Typography} from 'antd';
import {useState} from 'react';
import {Controller, useForm} from 'react-hook-form';
import {Link, useNavigate, useSearchParams} from 'react-router-dom';
import {createSource, getConnectors} from '../../api/management';
import {sourceFormSchema, type SourceForm} from './model';

const stepTitles = ['Chọn connector','Thông tin nhận diện','Credential reference','Phạm vi discovery','Review','Hoàn tất'];
export function SourceCreatePage() {
  const [params] = useSearchParams(); const navigate = useNavigate(); const [step, setStep] = useState(0);
  const connectors = useQuery({queryKey:['connectors'], queryFn:getConnectors});
  const available = (connectors.data?.items ?? []).filter(item => item.project_scope === 'THESIS_CORE' && item.runtime_status === 'AVAILABLE' && item.allowed_actions.includes('CREATE_SOURCE'));
  const {control, register, getValues, trigger, formState:{errors}} = useForm<SourceForm>({resolver:zodResolver(sourceFormSchema), defaultValues:{connector_key:(params.get('connector') as SourceForm['connector_key']) || 'mongodb', technical_owner_id:'operator'}});
  const mutation = useMutation({mutationFn: (values: SourceForm) => createSource({connector_key:values.connector_key, source_key:values.source_key, display_name:values.display_name, credential_ref:values.credential_ref, technical_owner_id:values.technical_owner_id, endpoint:{value:values.endpoint_value}, scope:{path:values.scope_value}})});
  const next = async () => {if (step === 4) {const valid=await trigger(); if(valid) mutation.mutate(getValues(), {onSuccess:()=>setStep(5)}); return;} setStep(value=>Math.min(4,value+1));};
  const values = getValues();
  if (!connectors.isLoading && available.length === 0) return <Result status="warning" title="Chưa có connector đủ evidence" subTitle="Chỉ connector core + AVAILABLE mới được phép tạo nguồn." extra={<Link to="/connectors"><Button>Xem catalog</Button></Link>}/>;
  return <Space direction="vertical" size="large" style={{width:'100%'}}><div><Typography.Title level={2}>Tạo nguồn dữ liệu</Typography.Title><Typography.Text type="secondary">Wizard sáu bước; hệ thống chỉ lưu credential reference.</Typography.Text></div><Steps current={step} responsive items={stepTitles.map(title=>({title}))}/><Card loading={connectors.isLoading}>
    {mutation.isError && <Alert type="error" showIcon message="Không tạo được nguồn" description={mutation.error.message}/>} 
    {step===0 && <Form.Item label="Connector" validateStatus={errors.connector_key?'error':''}><Controller control={control} name="connector_key" render={({field})=><Select {...field} style={{width:360}} options={available.map(item=>({value:item.key,label:`${item.name_en} · ${item.provider}`}))}/>} /></Form.Item>}
    {step===1 && <><Form.Item label="Mã nguồn" help={errors.source_key?.message} validateStatus={errors.source_key?'error':''}><Input {...register('source_key')} placeholder="mongo-orders"/></Form.Item><Form.Item label="Tên hiển thị"><Input {...register('display_name')}/></Form.Item><Form.Item label="Technical owner"><Input {...register('technical_owner_id')}/></Form.Item></>}
    {step===2 && <Form.Item label="Credential reference" extra="Ví dụ: vault://data-platform/mongodb/orders. Không nhập password, token hoặc access key."><Input {...register('credential_ref')} autoComplete="off" aria-label="Credential reference"/></Form.Item>}
    {step===3 && <><Form.Item label="Endpoint / tài nguyên kỹ thuật"><Input {...register('endpoint_value')} placeholder="mongodb.internal:27017 hoặc bucket/drive"/></Form.Item><Form.Item label="Phạm vi discovery"><Input {...register('scope_value')} placeholder="database, prefix hoặc documents/report.pdf"/></Form.Item></>}
    {step===4 && <Descriptions bordered column={1} title="Review cấu hình đã che thông tin nhạy cảm"><Descriptions.Item label="Connector">{values.connector_key}</Descriptions.Item><Descriptions.Item label="Nguồn">{values.display_name} ({values.source_key})</Descriptions.Item><Descriptions.Item label="Credential">••••{values.credential_ref?.slice(-4)}</Descriptions.Item><Descriptions.Item label="Endpoint">{values.endpoint_value}</Descriptions.Item><Descriptions.Item label="Scope">{values.scope_value}</Descriptions.Item></Descriptions>}
    {step===5 && mutation.data && <Result status="success" title="Đã tạo nguồn" subTitle={`Receipt: ${mutation.data.source_id}`} extra={<Button type="primary" onClick={()=>navigate(`/sources/${mutation.data!.source_id}`)}>Mở chi tiết nguồn</Button>}/>}
    {step<5 && <Space style={{marginTop:24}}><Button disabled={step===0} onClick={()=>setStep(value=>value-1)}>Quay lại</Button><Button type="primary" loading={mutation.isPending} onClick={next}>{step===4?'Tạo nguồn':'Tiếp tục'}</Button></Space>}
  </Card></Space>;
}
