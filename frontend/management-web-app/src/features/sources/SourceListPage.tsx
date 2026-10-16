import {PlusOutlined, SearchOutlined} from '@ant-design/icons';
import {useQuery} from '@tanstack/react-query';
import {Alert, Button, Empty, Input, Select, Space, Table, Tag, Typography} from 'antd';
import {useMemo, useState} from 'react';
import {Link} from 'react-router-dom';
import {getSources} from '../../api/management';

export function SourceListPage() {
  const query = useQuery({queryKey: ['sources'], queryFn: getSources});
  const [search, setSearch] = useState(''); const [lifecycle, setLifecycle] = useState<string>();
  const data = useMemo(() => (query.data?.items ?? []).filter(item => (!search || `${item.display_name} ${item.source_key} ${item.connector_key}`.toLowerCase().includes(search.toLowerCase())) && (!lifecycle || item.lifecycle === lifecycle)), [query.data, search, lifecycle]);
  return <section><Space direction="vertical" size="large" style={{width: '100%'}}>
    <div className="page-heading"><div><Typography.Title level={2}>Nguồn dữ liệu</Typography.Title><Typography.Text type="secondary">Quản lý cấu hình, vòng đời và các lần chạy rõ ràng.</Typography.Text></div><Link to="/sources/new"><Button type="primary" icon={<PlusOutlined/>}>Tạo nguồn</Button></Link></div>
    <Space wrap><Input allowClear prefix={<SearchOutlined/>} placeholder="Tìm tên hoặc mã nguồn" value={search} onChange={event => setSearch(event.target.value)}/><Select allowClear placeholder="Vòng đời" value={lifecycle} onChange={setLifecycle} options={['DRAFT','ACTIVE','DISABLED'].map(value => ({value,label:value}))}/><Button onClick={() => query.refetch()} loading={query.isFetching}>Làm mới</Button></Space>
    {query.isError && <Alert type="error" showIcon message="Không tải được nguồn dữ liệu" description={query.error.message}/>} 
    <Table rowKey="source_id" loading={query.isLoading} dataSource={data} locale={{emptyText: <Empty description="Chưa có nguồn dữ liệu"/>}} pagination={{pageSize: 10}} columns={[
      {title:'Nguồn', dataIndex:'display_name', sorter:(a,b)=>a.display_name.localeCompare(b.display_name), render:(value, item)=><Link to={`/sources/${item.source_id}`}>{value}</Link>},
      {title:'Connector', dataIndex:'connector_name'}, {title:'Vòng đời', dataIndex:'lifecycle', render:value=><Tag>{value}</Tag>},
      {title:'Validation', dataIndex:'validation_state'}, {title:'Discovery', dataIndex:'discovery_state'},
      {title:'Lần chạy cuối', dataIndex:'last_run', render:value=>value ?? '—'}, {title:'Owner', dataIndex:'technical_owner_id'},
      {title:'Cập nhật', dataIndex:'updated_at', sorter:(a,b)=>a.updated_at.localeCompare(b.updated_at), render:value=>new Date(value).toLocaleString('vi-VN')},
    ]}/>
  </Space></section>;
}
