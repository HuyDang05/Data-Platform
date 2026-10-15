import {Alert, Button, Empty, Skeleton} from 'antd';
import {ReloadOutlined} from '@ant-design/icons';

export function LoadingState({label = 'Đang tải dữ liệu…'}: {label?: string}) {
  return <section aria-label={label} aria-busy="true"><Skeleton active paragraph={{rows: 4}} /></section>;
}

export function EmptyState({description = 'Chưa có dữ liệu để hiển thị.'}: {description?: string}) {
  return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description={description} />;
}

export function ErrorState({error, retry}: {error: Error; retry: () => void}) {
  return (
    <Alert
      type="error"
      showIcon
      message="Không thể tải dữ liệu"
      description={error.message}
      action={<Button icon={<ReloadOutlined />} onClick={retry}>Thử lại</Button>}
    />
  );
}
