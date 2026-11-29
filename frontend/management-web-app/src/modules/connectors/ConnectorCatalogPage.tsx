import {useQuery} from '@tanstack/react-query';
import {Drawer} from 'antd';
import {useState} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {isApiError} from '../../shared/api';
import {useSession} from '../../shared/api/SessionProvider';
import {ConnectorLogo} from '../../shared/ui/connectors/ConnectorLogo';
import {Icon} from '../../shared/ui/Icon';
import {IdChip} from '../../shared/ui/IdChip';
import {LiveIndicator, PageHeader} from '../../shared/ui/PageHeader';
import {StatusBadge} from '../../shared/ui/StatusBadge';
import {
  ACTION_LABELS, ALL_ACTIONS, canCreate, CATEGORY_LABELS, connectorQueries, displayName, filterConnectors, isFiltered,
  isUsable, KIND_LABELS, NO_FILTERS, NOT_USABLE_FALLBACK, SEGMENTS, STATUS_LABELS, type Connector, type Filters,
} from '../../shared/connectors/connectorsModel';
import './connectors.css';

const SECTIONS = [
  {scope: 'THESIS_CORE', title: 'Trong phạm vi khóa luận'},
  {scope: 'CATALOG_ONLY', title: 'Chỉ hiển thị catalog'},
] as const;

export function ConnectorCatalogPage() {
  const {session} = useSession();
  const catalog = useQuery(connectorQueries.list(session));
  const sources = useQuery(connectorQueries.sources(session));
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  // The open drawer lives in the URL (/sources/connectors/:connectorKey) so a connector can be linked to.
  const {connectorKey} = useParams();
  const navigate = useNavigate();
  const selectedKey = connectorKey ?? null;
  const setSelectedKey = (key: string | null) => navigate(key ? `/sources/connectors/${encodeURIComponent(key)}` : '/sources/connectors');

  const items = catalog.data?.items ?? [];
  const visible = filterConnectors(items, filters);
  const selected = items.find(item => item.key === selectedKey) ?? null;
  const count = (status: string) => items.filter(item => status === 'ALL' || item.runtime_status === status).length;
  const failed = catalog.isError;
  const error = failed && isApiError(catalog.error) ? catalog.error : null;
  const toggleCategory = (code: string) => setFilters(current => ({
    ...current,
    categories: current.categories.includes(code) ? current.categories.filter(item => item !== code) : [...current.categories, code],
  }));

  return (
    <div className="cc">
      <PageHeader
        overline="L5-M02 · Source & Connector"
        title="Connector"
        description="Danh mục connector do Layer 1 công bố. Chỉ connector có hành động “Tạo nguồn” mới dùng được thật."
        actions={<Link className="dp-btn" to="/sources">Xem nguồn dữ liệu</Link>}
        live={<LiveIndicator updatedAt={catalog.dataUpdatedAt} refreshing={catalog.isFetching} onRefresh={() => void catalog.refetch()} />}
      />
      <div role="note" className="cc__note">
        <Icon name="info" size={16} />
        <span><b>Hiển thị trong catalog không có nghĩa là dùng được.</b> Thẻ viền đứt, nhãn “Chưa triển khai” chỉ để tham khảo và không thể tạo nguồn.</span>
      </div>

      <div className={`cc__bar${catalog.isPending || failed ? ' is-off' : ''}`}>
        <div className="cc__bar-row">
          <label className="cc__search">
            <Icon name="search" size={14} />
            <input
              value={filters.query}
              onChange={event => setFilters({...filters, query: event.target.value})}
              placeholder="Tìm connector, nhà cung cấp, key…"
              aria-label="Tìm connector"
              data-filter
            />
          </label>
          <div role="radiogroup" aria-label="Trạng thái" className="cc__seg">
            {SEGMENTS.map(([value, label]) => (
              <button key={value} type="button" role="radio" aria-checked={filters.status === value} onClick={() => setFilters({...filters, status: value})}>
                {label}<span>{count(value)}</span>
              </button>
            ))}
          </div>
          <span className="cc__spacer" />
          <span className="cc__shown">Hiển thị {visible.length}/{items.length}</span>
          {isFiltered(filters) ? <button type="button" className="cc__link" onClick={() => setFilters(NO_FILTERS)}>Xóa bộ lọc</button> : null}
        </div>
        <div className="cc__bar-row">
          <span className="dp-overline">Danh mục</span>
          {Object.entries(CATEGORY_LABELS).map(([code, label]) => {
            const on = filters.categories.includes(code);
            return (
              <button key={code} type="button" className={`cc__cat${on ? ' is-on' : ''}`} aria-pressed={on} title={code} onClick={() => toggleCategory(code)}>
                {on ? <Icon name="ok" size={12} /> : null}{label}
              </button>
            );
          })}
        </div>
      </div>

      {catalog.isPending ? <Skeleton /> : null}
      {failed ? (
        <div role="alert" className="cc__error">
          <span className="cc__error-icon"><Icon name="alert" size={20} /></span>
          <strong>Không tải được catalog connector</strong>
          <span className="cc__error-text">Management API trả lỗi khi đọc danh mục connector. Danh sách cũ không được hiển thị để tránh nhầm trạng thái.</span>
          <code>{error?.code ?? 'CATALOG_FETCH_FAILED'}{error?.status ? ` · HTTP ${error.status}` : ''}</code>
          {error?.correlationId ? <span className="cc__error-corr">Correlation ID <IdChip value={error.correlationId} /></span> : null}
          <button type="button" className="dp-btn dp-btn--primary" onClick={() => void catalog.refetch()}><Icon name="refresh" size={14} />Thử lại</button>
        </div>
      ) : null}
      {catalog.isSuccess && visible.length === 0 ? (
        <div className="cc__empty">
          <strong>{items.length === 0 ? 'Backend chưa công bố connector nào' : 'Không có connector khớp bộ lọc'}</strong>
          {items.length > 0 ? <button type="button" className="dp-btn" onClick={() => setFilters(NO_FILTERS)}>Xóa bộ lọc</button> : null}
        </div>
      ) : null}

      {catalog.isSuccess ? SECTIONS.map(section => {
        const cards = visible.filter(item => (section.scope === 'THESIS_CORE') === (item.project_scope === 'THESIS_CORE'));
        if (cards.length === 0) return null;
        return (
          <section key={section.scope} className="cc__section" aria-label={section.title}>
            <div className="cc__section-head"><span className="dp-overline">{section.title}</span><span className="cc__count">{cards.length}</span></div>
            <div className="cc__grid">
              {cards.map(connector => <ConnectorCard key={connector.key} connector={connector} onOpen={() => setSelectedKey(connector.key)} />)}
            </div>
          </section>
        );
      }) : null}

      <Drawer
        open={selected !== null}
        onClose={() => setSelectedKey(null)}
        size={560}
        title={selected ? <DrawerTitle connector={selected} /> : null}
        footer={selected ? <DrawerFooter connector={selected} /> : null}
        destroyOnHidden
      >
        {selected ? <DrawerBody connector={selected} sources={sources.data?.items ?? []} sourcesState={sources.isPending ? 'loading' : sources.isError ? 'error' : 'ready'} /> : null}
      </Drawer>
    </div>
  );
}

function Logo({connector, size}: {connector: Connector; size: 32 | 40}) {
  return <span className={`cc__logo cc__logo--${size}`}><ConnectorLogo connectorKey={connector.key} connectorName={displayName(connector)} /></span>;
}

function ConnectorCard({connector, onOpen}: {connector: Connector; onOpen: () => void}) {
  const usable = isUsable(connector);
  const caps = connector.native_capabilities;
  const kind = connector.accepted_data_kinds[0];
  return (
    <div
      role="button"
      tabIndex={0}
      className={`cc__card${usable ? '' : ' is-ref'}`}
      aria-label={`${displayName(connector)} — ${STATUS_LABELS[connector.runtime_status] ?? connector.runtime_status}`}
      onClick={onOpen}
      onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onOpen(); } }}
    >
      <div className="cc__card-head">
        <Logo connector={connector} size={32} />
        <span className="cc__card-title"><strong>{displayName(connector)}</strong><small>{connector.provider}</small></span>
      </div>
      <div className="cc__card-row">
        <StatusBadge code={connector.runtime_status} label={STATUS_LABELS[connector.runtime_status]} size="sm" />
        <span className="cc__pill">{kind ? (KIND_LABELS[kind] ?? kind) : 'Ngoài data kind khóa luận'}</span>
      </div>
      <div className="cc__caps">
        {caps.slice(0, 3).map(cap => <span key={cap} className="cc__cap">{cap}</span>)}
        {caps.length > 3 ? <span className="cc__more">+{caps.length - 3}</span> : null}
      </div>
      <div className="cc__card-foot">
        {canCreate(connector) ? (
          <>
            <span className="cc__ready"><Icon name="ok" size={13} />Sẵn sàng dùng</span>
            <Link className="cc__create" to={`/sources/new?connector=${encodeURIComponent(connector.key)}`} onClick={event => event.stopPropagation()}><Icon name="plus" size={13} />Tạo nguồn</Link>
          </>
        ) : (
          <span className="cc__faint" title={connector.disabled_reason ?? NOT_USABLE_FALLBACK}><Icon name="info" size={12} />{shortReason(connector)}</span>
        )}
      </div>
    </div>
  );
}

/** One short line for the card; the full backend reason stays in the tooltip and the drawer footer. */
function shortReason(connector: Connector): string {
  if (connector.runtime_status === 'NOT_IMPLEMENTED') return 'Chỉ để tham khảo';
  if (connector.runtime_status === 'DISABLED') return 'Đã tắt';
  if (isUsable(connector)) return 'Đã kiểm thử · chưa mở tạo nguồn';
  return 'Chưa dùng được';
}

function DrawerTitle({connector}: {connector: Connector}) {
  return (
    <span className="cc__dtitle">
      <Logo connector={connector} size={40} />
      <span><strong>{displayName(connector)}</strong><small>{connector.provider}<code>{connector.key}</code></small></span>
    </span>
  );
}

function DrawerBody({connector, sources, sourcesState}: {connector: Connector; sources: readonly {source_id: string; display_name: string; connector_key: string; lifecycle: string}[]; sourcesState: 'loading' | 'error' | 'ready'}) {
  const using = sources.filter(source => source.connector_key === connector.key);
  return (
    <div className="cc__dbody">
      <DSection title="Trạng thái">
        <div className="cc__kv-table">
          <div className="cc__kv"><span title="runtime_status">Trạng thái</span><StatusBadge code={connector.runtime_status} label={STATUS_LABELS[connector.runtime_status]} size="sm" /></div>
          <div className="cc__kv"><span title="adapter_available">Có adapter chạy thật</span><span className={connector.adapter_available ? 'cc__yes' : 'cc__faint'}><Icon name={connector.adapter_available ? 'ok' : 'x'} size={14} />{connector.adapter_available ? 'Có' : 'Không'}</span></div>
          <div className="cc__kv"><span title="config_schema_version">Phiên bản schema cấu hình</span><span className="cc__mono">{connector.config_schema_version ?? 'Chưa có'}</span></div>
        </div>
      </DSection>
      <DSection title="Năng lực gốc">
        <div className="cc__wrap">{connector.native_capabilities.map(cap => <span key={cap} className="cc__cap cc__cap--lg">{cap}</span>)}</div>
      </DSection>
      <DSection title="Loại dữ liệu chấp nhận">
        {connector.accepted_data_kinds.length === 0
          ? <span className="cc__faint">Không thuộc data kind của khóa luận.</span>
          : <div className="cc__wrap">{connector.accepted_data_kinds.map(kind => <span key={kind} className="cc__kind"><b>{KIND_LABELS[kind] ?? kind}</b><code>{kind}</code></span>)}</div>}
      </DSection>
      <DSection title="Hành động được phép">
        <div className="cc__actions">
          {ALL_ACTIONS.map(action => {
            const on = connector.allowed_actions.includes(action);
            return (
              <span key={action} className={`cc__action${on ? '' : ' is-off'}`}>
                <Icon name={on ? 'ok' : 'x'} size={14} /><span>{ACTION_LABELS[action]}</span><code>{action}</code>
              </span>
            );
          })}
        </div>
      </DSection>
      {connector.documentation_summary ? <DSection title="Mô tả"><p className="cc__desc">{connector.documentation_summary}</p></DSection> : null}
      <DSection title="Nguồn đang dùng connector này">
        {sourcesState === 'loading' ? <div className="dp-skeleton" style={{height: 44}} /> : null}
        {sourcesState === 'error' ? <span className="cc__faint">Không đọc được danh sách nguồn.</span> : null}
        {sourcesState === 'ready' && using.length === 0 ? <div className="cc__none">Chưa có nguồn nào dùng connector này.</div> : null}
        {using.map(source => (
          <Link key={source.source_id} className="cc__source" to={`/sources/${source.source_id}`}>
            <span className="cc__source-name">{source.display_name}</span>
            <IdChip value={source.source_id} />
            <StatusBadge code={source.lifecycle} size="sm" />
            <Icon name="chevRight" size={14} />
          </Link>
        ))}
      </DSection>
    </div>
  );
}

function DrawerFooter({connector}: {connector: Connector}) {
  return canCreate(connector) ? (
    <Link className="dp-btn dp-btn--primary cc__footer-btn" to={`/sources/new?connector=${encodeURIComponent(connector.key)}`}><Icon name="plus" size={14} />Tạo nguồn với connector này</Link>
  ) : (
    <div role="note" className="cc__note cc__note--flat"><Icon name="info" size={16} /><span>{connector.disabled_reason ?? 'Connector chưa có bằng chứng conformance — chỉ xem.'}</span></div>
  );
}

function DSection({title, children}: {title: string; children: React.ReactNode}) {
  return <div className="cc__dsec"><span className="dp-overline">{title}</span>{children}</div>;
}

function Skeleton() {
  return (
    <div className="cc__section" aria-busy="true" role="status" aria-label="Đang tải catalog">
      <div className="dp-skeleton" style={{height: 16, width: 220}} />
      <div className="cc__grid">
        {Array.from({length: 8}, (_, index) => (
          <div key={index} className="cc__card cc__card--skeleton">
            <div className="cc__card-head"><div className="dp-skeleton" style={{width: 32, height: 32}} /><div style={{flex: 1, display: 'flex', flexDirection: 'column', gap: 6}}><div className="dp-skeleton" style={{height: 14, width: '70%'}} /><div className="dp-skeleton" style={{height: 10, width: '45%'}} /></div></div>
            <div className="dp-skeleton" style={{height: 20, width: '60%'}} />
            <div className="dp-skeleton" style={{height: 20, width: '85%'}} />
            <div className="dp-skeleton" style={{height: 28, marginTop: 'auto'}} />
          </div>
        ))}
      </div>
    </div>
  );
}
