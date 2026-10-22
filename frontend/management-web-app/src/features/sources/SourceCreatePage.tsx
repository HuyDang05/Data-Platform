import {zodResolver} from '@hookform/resolvers/zod';
import {useMutation, useQuery} from '@tanstack/react-query';
import {Alert, Button, Card, Descriptions, Form, Input, Result, Select, Space, Steps, Typography} from 'antd';
import {useState} from 'react';
import {Controller, useForm, useWatch} from 'react-hook-form';
import {Link, useNavigate} from 'react-router-dom';
import {createSource, getConnectors} from '../../api/management';
import {sourceFormSchema, type SourceCreateRequest, type SourceForm} from './model';

const stepTitles = ['Chọn connector', 'Thông tin nhận diện', 'Xác thực Atlas', 'Phạm vi discovery', 'Review', 'Hoàn tất'];

const fieldsByStep: Record<number, (keyof SourceForm)[]> = {
  0: ['connector_key'],
  1: ['source_key', 'display_name', 'technical_owner_id'],
  2: ['username', 'password', 'auth_source'],
  3: ['srv_host', 'database'],
};

function toSourceRequest(values: SourceForm): SourceCreateRequest {
  const splitCollections = (value?: string) => value?.split(',').map(item => item.trim()).filter(Boolean);
  return {
    connector_key: 'mongodb',
    source_key: values.source_key,
    display_name: values.display_name,
    credential: {username: values.username, password: values.password, auth_source: values.auth_source},
    technical_owner_id: values.technical_owner_id,
    endpoint: {srv_host: values.srv_host, database: values.database, tls_mode: 'REQUIRED'},
    scope: {
      database: values.database,
      include_collections: splitCollections(values.include_collections),
      exclude_collections: splitCollections(values.exclude_collections),
    },
  };
}

export function SourceCreatePage() {
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const connectors = useQuery({queryKey: ['connectors'], queryFn: getConnectors});
  const available = (connectors.data?.items ?? []).filter(item =>
    item.project_scope === 'THESIS_CORE'
    && item.runtime_status === 'AVAILABLE'
    && item.allowed_actions.includes('CREATE_SOURCE'),
  );
  const {control, handleSubmit, trigger, formState: {errors}} = useForm<SourceForm>({
    resolver: zodResolver(sourceFormSchema),
    shouldUnregister: false,
    defaultValues: {
      connector_key: 'mongodb', source_key: '', display_name: '', technical_owner_id: 'operator',
      username: '', password: '', auth_source: 'admin', srv_host: '', database: '',
      include_collections: '', exclude_collections: '',
    },
  });
  const values = useWatch({control});
  const mutation = useMutation({mutationFn: (form: SourceForm) => createSource(toSourceRequest(form))});

  const next = async () => {
    if (step === 4) {
      await handleSubmit(form => mutation.mutate(form, {onSuccess: () => setStep(5)}))();
      return;
    }
    if (await trigger(fieldsByStep[step])) setStep(current => Math.min(4, current + 1));
  };

  if (!connectors.isLoading && available.length === 0) {
    return <Result status="warning" title="Chưa có connector đủ evidence" subTitle="Chỉ connector core + AVAILABLE mới được phép tạo nguồn." extra={<Link to="/connectors"><Button>Xem catalog</Button></Link>} />;
  }

  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <div><Typography.Title level={2}>Tạo nguồn dữ liệu</Typography.Title><Typography.Text type="secondary">Wizard sáu bước; hệ thống chỉ lưu credential reference.</Typography.Text></div>
    <Steps current={step} responsive items={stepTitles.map(title => ({title}))} />
    <Card loading={connectors.isLoading}>
      {mutation.isError && <Alert type="error" showIcon title="Không tạo được nguồn" description={mutation.error.message} />}

      {step === 0 && <Form.Item label="Connector" validateStatus={errors.connector_key ? 'error' : ''}>
        <Controller control={control} name="connector_key" render={({field}) => <Select {...field} aria-label="Connector" style={{width: 360}} options={available.map(item => ({value: item.key, label: `${item.name_en} · ${item.provider}`}))} />} />
      </Form.Item>}

      {step === 1 && <>
        <Form.Item label="Mã nguồn" help={errors.source_key?.message} validateStatus={errors.source_key ? 'error' : ''}>
          <Controller control={control} name="source_key" render={({field}) => <Input {...field} aria-label="Mã nguồn" placeholder="mongo-orders" />} />
        </Form.Item>
        <Form.Item label="Tên hiển thị" help={errors.display_name?.message} validateStatus={errors.display_name ? 'error' : ''}>
          <Controller control={control} name="display_name" render={({field}) => <Input {...field} aria-label="Tên hiển thị" />} />
        </Form.Item>
        <Form.Item label="Technical owner" help={errors.technical_owner_id?.message} validateStatus={errors.technical_owner_id ? 'error' : ''}>
          <Controller control={control} name="technical_owner_id" render={({field}) => <Input {...field} aria-label="Technical owner" />} />
        </Form.Item>
      </>}

      {step === 2 && <>
        <Form.Item label="Atlas username" help={errors.username?.message} validateStatus={errors.username ? 'error' : ''}>
          <Controller control={control} name="username" render={({field}) => <Input {...field} aria-label="Atlas username" autoComplete="username" />} />
        </Form.Item>
        <Form.Item label="Atlas password" help={errors.password?.message} validateStatus={errors.password ? 'error' : ''} extra="Mật khẩu chỉ được gửi một lần tới credential vault phía server và không xuất hiện trong receipt.">
          <Controller control={control} name="password" render={({field}) => <Input.Password {...field} aria-label="Atlas password" autoComplete="new-password" />} />
        </Form.Item>
        <Form.Item label="Authentication database" help={errors.auth_source?.message} validateStatus={errors.auth_source ? 'error' : ''}>
          <Controller control={control} name="auth_source" render={({field}) => <Input {...field} aria-label="Authentication database" placeholder="admin" />} />
        </Form.Item>
      </>}

      {step === 3 && <>
        <Form.Item label="Atlas SRV host" help={errors.srv_host?.message} validateStatus={errors.srv_host ? 'error' : ''} extra="Ví dụ cluster0.xxxxx.mongodb.net; không dán mongodb+srv:// hoặc credential.">
          <Controller control={control} name="srv_host" render={({field}) => <Input {...field} aria-label="Atlas SRV host" placeholder="cluster0.xxxxx.mongodb.net" />} />
        </Form.Item>
        <Form.Item label="Database" help={errors.database?.message} validateStatus={errors.database ? 'error' : ''}>
          <Controller control={control} name="database" render={({field}) => <Input {...field} aria-label="Database" placeholder="sales" />} />
        </Form.Item>
        <Form.Item label="Chỉ include collections" extra="Tùy chọn, phân cách bằng dấu phẩy">
          <Controller control={control} name="include_collections" render={({field}) => <Input {...field} aria-label="Chỉ include collections" placeholder="orders,customers" />} />
        </Form.Item>
        <Form.Item label="Loại trừ collections" extra="Tùy chọn, phân cách bằng dấu phẩy">
          <Controller control={control} name="exclude_collections" render={({field}) => <Input {...field} aria-label="Loại trừ collections" />} />
        </Form.Item>
      </>}

      {step === 4 && <Descriptions bordered column={1} title="Review cấu hình đã che thông tin nhạy cảm">
        <Descriptions.Item label="Connector">MongoDB Atlas</Descriptions.Item>
        <Descriptions.Item label="Nguồn">{values.display_name} ({values.source_key})</Descriptions.Item>
        <Descriptions.Item label="Username">{values.username}</Descriptions.Item>
        <Descriptions.Item label="Password">••••••••</Descriptions.Item>
        <Descriptions.Item label="SRV host">{values.srv_host}</Descriptions.Item>
        <Descriptions.Item label="Database">{values.database}</Descriptions.Item>
        <Descriptions.Item label="Include collections">{values.include_collections || 'Tất cả'}</Descriptions.Item>
        <Descriptions.Item label="Exclude collections">{values.exclude_collections || 'Không có'}</Descriptions.Item>
      </Descriptions>}

      {step === 5 && mutation.data && <Result status="success" title="Đã tạo nguồn" subTitle={`Receipt: ${mutation.data.source_id}`} extra={<Button type="primary" onClick={() => navigate(`/sources/${mutation.data!.source_id}`)}>Mở chi tiết nguồn</Button>} />}

      {step < 5 && <Space style={{marginTop: 24}}>
        <Button disabled={step === 0 || mutation.isPending} onClick={() => setStep(current => current - 1)}>Quay lại</Button>
        <Button type="primary" loading={mutation.isPending} onClick={() => void next()}>{step === 4 ? 'Tạo nguồn' : 'Tiếp tục'}</Button>
      </Space>}
    </Card>
  </Space>;
}
