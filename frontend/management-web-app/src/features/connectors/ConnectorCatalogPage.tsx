import {ClearOutlined, FilterOutlined, ReloadOutlined} from '@ant-design/icons';
import {zodResolver} from '@hookform/resolvers/zod';
import {useQuery} from '@tanstack/react-query';
import {Button, Card, Col, Row, Select, Space, Typography} from 'antd';
import {Controller, useForm} from 'react-hook-form';
import {z} from 'zod';
import {getConnectors} from '../../api/management';
import {EmptyState, ErrorState, LoadingState} from '../../components/AsyncState';
import {emptyFilters, filterConnectors, labels, type CatalogFilters} from '../management/model';
import {ConnectorCard} from './ConnectorCard';

const filterSchema = z.object({category: z.string().optional(), scope: z.string().optional(), dataKind: z.string().optional(), status: z.string().optional(), provider: z.string().optional()});
const {Title, Paragraph, Text} = Typography;

export function ConnectorCatalogPage() {
  const query = useQuery({queryKey: ['connectors'], queryFn: getConnectors});
  const {control, watch, reset} = useForm<CatalogFilters>({resolver: zodResolver(filterSchema), defaultValues: emptyFilters});
  const filters = watch();
  if (query.isPending) return <LoadingState label="Đang tải danh mục connector" />;
  if (query.isError) return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  const items = query.data.items;
  const filtered = filterConnectors(items, filters);
  const options = (values: string[]) => [...new Set(values)].sort().map((value) => ({value, label: value}));
  return (
    <div className="page-stack">
      <header className="page-heading"><div><Text className="eyebrow">CONNECTOR CATALOG</Text><Title level={1}>Danh mục kết nối</Title><Paragraph>Khám phá 15 connector chính thức và trạng thái sẵn sàng do backend quyết định.</Paragraph></div><Button icon={<ReloadOutlined spin={query.isFetching} />} onClick={() => void query.refetch()}>Làm mới</Button></header>
      <Card className="filter-panel" title={<Space><FilterOutlined />Bộ lọc</Space>} extra={<Button type="text" icon={<ClearOutlined />} onClick={() => reset(emptyFilters)}>Xóa lọc</Button>}>
        <div className="filter-grid">
          <Controller name="category" control={control} render={({field}) => <Select {...field} allowClear placeholder="Native category" options={Object.entries(labels.category).map(([value, label]) => ({value, label}))} />} />
          <Controller name="scope" control={control} render={({field}) => <Select {...field} allowClear placeholder="Project scope" options={Object.entries(labels.scope).map(([value, label]) => ({value, label}))} />} />
          <Controller name="dataKind" control={control} render={({field}) => <Select {...field} allowClear placeholder="Accepted data kind" options={Object.entries(labels.kind).map(([value, label]) => ({value, label}))} />} />
          <Controller name="status" control={control} render={({field}) => <Select {...field} allowClear placeholder="Runtime status" options={Object.entries(labels.status).map(([value, label]) => ({value, label}))} />} />
          <Controller name="provider" control={control} render={({field}) => <Select {...field} allowClear showSearch placeholder="Provider" options={options(items.map((item) => item.provider))} />} />
        </div>
      </Card>
      <div className="result-line"><Text strong>{filtered.length} / {items.length} connectors</Text>{query.isFetching && <Text type="secondary">Dữ liệu đang làm mới</Text>}</div>
      {filtered.length ? <Row gutter={[16, 16]}>{filtered.map((connector) => <Col xs={24} md={12} xl={8} key={connector.key}><ConnectorCard connector={connector} /></Col>)}</Row> : <EmptyState description="Không có connector phù hợp. Hãy xóa bớt bộ lọc." />}
    </div>
  );
}
