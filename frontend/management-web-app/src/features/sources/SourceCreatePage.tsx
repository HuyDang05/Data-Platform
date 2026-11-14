import {zodResolver} from '@hookform/resolvers/zod';
import {useMutation, useQuery} from '@tanstack/react-query';
import {Alert, Button, Card, Checkbox, Descriptions, Form, Input, InputNumber, Result, Select, Space, Steps, Typography, Upload} from 'antd';
import {useState} from 'react';
import {Controller, useForm, useWatch} from 'react-hook-form';
import {Link, useNavigate, useSearchParams} from 'react-router-dom';
import {createSource, getConnectors} from '../../api/management';
import {sourceFormSchema, type SourceCreateRequest, type SourceForm} from './model';

const splitCsv = (value: string) => value.split(',').map(item => item.trim()).filter(Boolean);

function serviceAccountEmail(value: string) {
  try {
    const email = (JSON.parse(value) as {client_email?: unknown}).client_email;
    return typeof email === 'string' ? email : '';
  } catch {
    return '';
  }
}

function maskEmail(email: string) {
  const [name, domain] = email.split('@');
  return name && domain ? `${name.slice(0, 3)}•••@${domain}` : 'Không đọc được';
}

function toSourceRequest(values: SourceForm): SourceCreateRequest {
  if (values.connector_key === 'google-drive') {
    const sharedDriveId = values.shared_drive_id.trim();
    return {
      connector_key: 'google-drive', source_key: values.source_key, display_name: values.display_name,
      credential: {service_account_json: values.service_account_json},
      technical_owner_id: values.technical_owner_id, business_owner_id: values.business_owner_id,
      endpoint: {shared_drive_id: sharedDriveId || null},
      scope: {
        root_folder_ids: splitCsv(values.root_folder_ids), recursive: values.recursive,
        include_mime_types: splitCsv(values.include_mime_types), include_shared_drives: Boolean(sharedDriveId),
        include_shortcuts: values.include_shortcuts, max_depth: values.max_depth,
      },
    };
  }
  return {
    connector_key: 'mongodb', source_key: values.source_key, display_name: values.display_name,
    credential: {username: values.username, password: values.password, auth_source: values.auth_source},
    technical_owner_id: values.technical_owner_id, business_owner_id: values.business_owner_id,
    endpoint: {srv_host: values.srv_host, database: values.database, tls_mode: 'REQUIRED'},
    scope: {
      database: values.database, include_collections: splitCsv(values.include_collections),
      exclude_collections: splitCsv(values.exclude_collections), id_bson_type: values.id_bson_type,
    },
  };
}

export function SourceCreatePage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const requestedConnector = searchParams.get('connector');
  const initialConnector = requestedConnector === 'google-drive' ? 'google-drive' : 'mongodb';
  const [step, setStep] = useState(0);
  const connectors = useQuery({queryKey: ['connectors'], queryFn: getConnectors});
  const available = (connectors.data?.items ?? []).filter(item => item.project_scope === 'THESIS_CORE'
    && item.runtime_status === 'AVAILABLE' && item.allowed_actions.includes('CREATE_SOURCE'));
  const {control, handleSubmit, trigger, resetField, setValue, formState: {errors}} = useForm<SourceForm>({
    resolver: zodResolver(sourceFormSchema), shouldUnregister: false,
    defaultValues: {
      connector_key: initialConnector, source_key: '', display_name: '', technical_owner_id: 'operator', business_owner_id: 'operator',
      username: '', password: '', auth_source: 'admin', srv_host: '', database: '', include_collections: '',
      exclude_collections: '', id_bson_type: 'auto', service_account_json: '', root_folder_ids: '', shared_drive_id: '', recursive: true,
      include_mime_types: '', include_shortcuts: false, max_depth: 20,
    },
  });
  const values = useWatch({control}) as SourceForm;
  const isDrive = values.connector_key === 'google-drive';
  const stepTitles = ['Chọn connector', 'Thông tin nhận diện', isDrive ? 'Service Account' : 'Xác thực Atlas', 'Phạm vi discovery', 'Review', 'Hoàn tất'];
  const mutation = useMutation({mutationFn: (form: SourceForm) => createSource(toSourceRequest(form))});

  const fieldsForStep = (): (keyof SourceForm)[] => {
    if (step === 0) return ['connector_key'];
    if (step === 1) return ['source_key', 'display_name', 'technical_owner_id', 'business_owner_id'];
    if (step === 2) return isDrive ? ['service_account_json'] : ['username', 'password', 'auth_source'];
    if (step === 3) return isDrive
      ? ['root_folder_ids', 'shared_drive_id', 'recursive', 'include_mime_types', 'include_shortcuts', 'max_depth']
      : ['srv_host', 'database', 'include_collections', 'exclude_collections', 'id_bson_type'];
    return [];
  };

  const next = async () => {
    if (step === 4) {
      await handleSubmit(form => mutation.mutate(form, {onSuccess: () => {
        resetField(isDrive ? 'service_account_json' : 'password');
        setStep(5);
      }}))();
      return;
    }
    if (await trigger(fieldsForStep())) setStep(current => Math.min(4, current + 1));
  };

  if (!connectors.isLoading && available.length === 0) {
    return <Result status="warning" title="Chưa có connector đủ evidence" subTitle="Chỉ connector core + AVAILABLE mới được phép tạo nguồn." extra={<Link to="/connectors"><Button>Xem catalog</Button></Link>} />;
  }

  return <Space orientation="vertical" size="large" style={{width: '100%'}}>
    <div><Typography.Title level={2}>Tạo nguồn dữ liệu</Typography.Title><Typography.Text type="secondary">Wizard sáu bước; chỉ lưu credential reference và không tự chạy validation/discovery.</Typography.Text></div>
    <Steps current={step} responsive items={stepTitles.map(title => ({title}))} />
    <Card loading={connectors.isLoading}>
      {mutation.isError && <Alert type="error" showIcon title="Không tạo được nguồn" description={mutation.error.message} />}
      {step === 0 && <Form.Item label="Connector" validateStatus={errors.connector_key ? 'error' : ''}>
        <Controller control={control} name="connector_key" render={({field}) => <Select {...field} aria-label="Connector" style={{width: 360}} options={available.map(item => ({value: item.key, label: `${item.name_en} · ${item.provider}`}))} />} />
      </Form.Item>}
      {step === 1 && <IdentityFields control={control} errors={errors} isDrive={isDrive} />}
      {step === 2 && (isDrive
        ? <DriveCredential control={control} errors={errors} value={values.service_account_json} setValue={content => setValue('service_account_json', content, {shouldValidate: true})} />
        : <MongoCredential control={control} errors={errors} />)}
      {step === 3 && (isDrive
        ? <DriveScope control={control} errors={errors} />
        : <MongoScope control={control} errors={errors} />)}
      {step === 4 && <Review values={values} isDrive={isDrive} />}
      {step === 5 && mutation.data && <Result status="success" title="Đã tạo nguồn ở trạng thái nháp" subTitle={`Receipt: ${mutation.data.source_id} · DRAFT · validation/discovery NOT_RUN`} extra={<Button type="primary" onClick={() => navigate(`/sources/${mutation.data!.source_id}`)}>Mở chi tiết nguồn</Button>} />}
      {step < 5 && <Space style={{marginTop: 24}}>
        <Button disabled={step === 0 || mutation.isPending} onClick={() => setStep(current => current - 1)}>Quay lại</Button>
        <Button type="primary" loading={mutation.isPending} onClick={() => void next()}>{step === 4 ? 'Tạo nguồn' : 'Tiếp tục'}</Button>
      </Space>}
    </Card>
  </Space>;
}

type FormParts = {control: ReturnType<typeof useForm<SourceForm>>['control']; errors: ReturnType<typeof useForm<SourceForm>>['formState']['errors']};

function IdentityFields({control, errors, isDrive}: FormParts & {isDrive: boolean}) {
  return <>
    <Form.Item label="Mã nguồn" help={errors.source_key?.message} validateStatus={errors.source_key ? 'error' : ''}><Controller control={control} name="source_key" render={({field}) => <Input {...field} aria-label="Mã nguồn" placeholder={isDrive ? 'drive-finance' : 'mongo-orders'} />} /></Form.Item>
    <Form.Item label="Tên hiển thị" help={errors.display_name?.message} validateStatus={errors.display_name ? 'error' : ''}><Controller control={control} name="display_name" render={({field}) => <Input {...field} aria-label="Tên hiển thị" />} /></Form.Item>
    <Form.Item label="Technical owner" help={errors.technical_owner_id?.message} validateStatus={errors.technical_owner_id ? 'error' : ''}><Controller control={control} name="technical_owner_id" render={({field}) => <Input {...field} aria-label="Technical owner" />} /></Form.Item>
    <Form.Item label="Business owner" help={errors.business_owner_id?.message} validateStatus={errors.business_owner_id ? 'error' : ''} extra="Bắt buộc để publish manifest."><Controller control={control} name="business_owner_id" render={({field}) => <Input {...field} aria-label="Business owner" />} /></Form.Item>
  </>;
}

function MongoCredential({control, errors}: FormParts) {
  return <>
    <Form.Item label="Atlas username" help={errors.username?.message} validateStatus={errors.username ? 'error' : ''}><Controller control={control} name="username" render={({field}) => <Input {...field} aria-label="Atlas username" autoComplete="username" />} /></Form.Item>
    <Form.Item label="Atlas password" help={errors.password?.message} validateStatus={errors.password ? 'error' : ''} extra="Mật khẩu chỉ được gửi một lần tới credential vault phía server và không xuất hiện trong receipt."><Controller control={control} name="password" render={({field}) => <Input.Password {...field} aria-label="Atlas password" autoComplete="new-password" />} /></Form.Item>
    <Form.Item label="Authentication database" help={errors.auth_source?.message} validateStatus={errors.auth_source ? 'error' : ''}><Controller control={control} name="auth_source" render={({field}) => <Input {...field} aria-label="Authentication database" placeholder="admin" />} /></Form.Item>
  </>;
}

function DriveCredential({control, errors, value, setValue}: FormParts & {value: string; setValue: (value: string) => void}) {
  const email = serviceAccountEmail(value);
  return <>
    <Alert type="info" showIcon title="Chia sẻ từng root folder với Service Account" description="Thêm client_email làm Viewer cho mọi root folder. Với Shared Drive, thêm account làm thành viên có quyền xem metadata." style={{marginBottom: 16}} />
    <Form.Item label="Service Account JSON" help={errors.service_account_json?.message} validateStatus={errors.service_account_json ? 'error' : ''} extra="JSON chỉ được gửi một lần vào vault mã hóa; private_key không được lưu trong cấu hình nguồn hay hiển thị lại."><Controller control={control} name="service_account_json" render={({field}) => <Input.TextArea {...field} aria-label="Service Account JSON" rows={8} autoComplete="off" placeholder={'{"type":"service_account", ...}'} />} /></Form.Item>
    <Upload accept="application/json,.json" maxCount={1} showUploadList={false} beforeUpload={file => { void file.text().then(setValue); return false; }}><Button>Đọc từ file JSON</Button></Upload>
    {email && <Typography.Paragraph copyable={{text: email}} style={{marginTop: 12}}>client_email: {email}</Typography.Paragraph>}
  </>;
}

function MongoScope({control, errors}: FormParts) {
  return <>
    <Form.Item label="Atlas SRV host" help={errors.srv_host?.message} validateStatus={errors.srv_host ? 'error' : ''} extra="Ví dụ cluster0.xxxxx.mongodb.net; không dán URI hoặc credential."><Controller control={control} name="srv_host" render={({field}) => <Input {...field} aria-label="Atlas SRV host" placeholder="cluster0.xxxxx.mongodb.net" />} /></Form.Item>
    <Form.Item label="Database" help={errors.database?.message} validateStatus={errors.database ? 'error' : ''}><Controller control={control} name="database" render={({field}) => <Input {...field} aria-label="Database" placeholder="sales" />} /></Form.Item>
    <Form.Item label="Chỉ include collections" extra="Tùy chọn, phân cách bằng dấu phẩy"><Controller control={control} name="include_collections" render={({field}) => <Input {...field} aria-label="Chỉ include collections" placeholder="orders,customers" />} /></Form.Item>
    <Form.Item label="Loại trừ collections" extra="Tùy chọn, phân cách bằng dấu phẩy"><Controller control={control} name="exclude_collections" render={({field}) => <Input {...field} aria-label="Loại trừ collections" />} /></Form.Item>
    <Form.Item label="Kiểu MongoDB _id" extra="Nên để Tự động: discovery chỉ lấy mẫu tối đa 32 giá trị _id mỗi collection và ghi kiểu thực tế vào manifest."><Controller control={control} name="id_bson_type" render={({field}) => <Select {...field} aria-label="Kiểu MongoDB _id" options={[
      {value: 'auto', label: 'Tự động phát hiện (khuyến nghị)'},
      {value: 'objectId', label: 'ObjectId'}, {value: 'string', label: 'String'},
      {value: 'int', label: 'Int32'}, {value: 'long', label: 'Int64'}, {value: 'uuid', label: 'UUID binary'},
    ]} />} /></Form.Item>
  </>;
}

function DriveScope({control, errors}: FormParts) {
  return <>
    <Form.Item label="Root folder IDs" help={errors.root_folder_ids?.message} validateStatus={errors.root_folder_ids ? 'error' : ''} extra="Phân cách bằng dấu phẩy; hệ thống không tự khám phá ngoài các root này."><Controller control={control} name="root_folder_ids" render={({field}) => <Input {...field} aria-label="Root folder IDs" placeholder="folder-id-1,folder-id-2" />} /></Form.Item>
    <Form.Item label="Shared Drive ID" extra="Bỏ trống nếu các root thuộc My Drive"><Controller control={control} name="shared_drive_id" render={({field}) => <Input {...field} aria-label="Shared Drive ID" />} /></Form.Item>
    <Form.Item><Controller control={control} name="recursive" render={({field}) => <Checkbox checked={field.value} onChange={event => field.onChange(event.target.checked)}>Duyệt thư mục con</Checkbox>} /></Form.Item>
    <Form.Item label="MIME types" extra="Bỏ trống để nhận mọi loại file; phân cách bằng dấu phẩy"><Controller control={control} name="include_mime_types" render={({field}) => <Input {...field} aria-label="MIME types" placeholder="application/pdf,text/csv" />} /></Form.Item>
    <Form.Item><Controller control={control} name="include_shortcuts" render={({field}) => <Checkbox checked={field.value} onChange={event => field.onChange(event.target.checked)}>Ghi nhận shortcut như asset, không traverse target</Checkbox>} /></Form.Item>
    <Form.Item label="Độ sâu tối đa" help={errors.max_depth?.message} validateStatus={errors.max_depth ? 'error' : ''}><Controller control={control} name="max_depth" render={({field}) => <InputNumber {...field} aria-label="Độ sâu tối đa" min={1} max={100} />} /></Form.Item>
  </>;
}

function Review({values, isDrive}: {values: SourceForm; isDrive: boolean}) {
  return <Descriptions bordered column={1} title="Review cấu hình đã che thông tin nhạy cảm">
    <Descriptions.Item label="Connector">{isDrive ? 'Google Drive' : 'MongoDB Atlas'}</Descriptions.Item>
    <Descriptions.Item label="Nguồn">{values.display_name} ({values.source_key})</Descriptions.Item>
    <Descriptions.Item label="Business owner">{values.business_owner_id}</Descriptions.Item>
    {!isDrive && <><Descriptions.Item label="Username">{values.username}</Descriptions.Item><Descriptions.Item label="Password">••••••••</Descriptions.Item><Descriptions.Item label="SRV host">{values.srv_host}</Descriptions.Item><Descriptions.Item label="Database">{values.database}</Descriptions.Item><Descriptions.Item label="Include collections">{values.include_collections || 'Tất cả'}</Descriptions.Item><Descriptions.Item label="Exclude collections">{values.exclude_collections || 'Không có'}</Descriptions.Item><Descriptions.Item label="Kiểu _id">{values.id_bson_type === 'auto' ? 'Tự động theo từng collection' : values.id_bson_type}</Descriptions.Item></>}
    {isDrive && <><Descriptions.Item label="Service Account">{maskEmail(serviceAccountEmail(values.service_account_json))}</Descriptions.Item><Descriptions.Item label="Private key">•••••••• (chỉ gửi một lần)</Descriptions.Item><Descriptions.Item label="Root folders">{values.root_folder_ids}</Descriptions.Item><Descriptions.Item label="Shared Drive">{values.shared_drive_id || 'My Drive'}</Descriptions.Item><Descriptions.Item label="Recursive / max depth">{values.recursive ? 'Có' : 'Không'} / {values.max_depth}</Descriptions.Item><Descriptions.Item label="MIME types">{values.include_mime_types || 'Tất cả'}</Descriptions.Item></>}
  </Descriptions>;
}
