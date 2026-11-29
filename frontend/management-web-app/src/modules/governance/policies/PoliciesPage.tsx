import {useQuery} from '@tanstack/react-query';
import {useState} from 'react';
import {useSearchParams} from 'react-router-dom';
import {z} from 'zod';
import {apiGet, getAccessPolicies, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {NotConfiguredState} from '../../../shared/ui/NotConfiguredState';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {failureOf} from '../../../shared/api/failure';
import {
  accessDocs, ENFORCEMENT, genericDoc, GROUPS, headOf, listItems, nameOf, STATE_TONE,
  type Cell, type PolicyDoc, type PolicyKey, type Section,
} from './policiesModel';
import '../../../shared/styles/controls.css';
import '../../../shared/styles/processingRuns.css';
import '../../../shared/styles/entities.css';
import './policies.css';
import {useAutoDismiss} from '../../../shared/ui/useAutoDismiss';

/** `?policy=m04` (e.g. the old /pipeline/normalization link) opens that group directly. */
const POLICY_KEYS = ['access', 'm04', 'm05', 'm06', 'm07', 'm08', 'ret'];
type Tab = 'struct' | 'json' | 'enf';
const loose = z.looseObject({});

function useRoute(session: {organizationId: string; roles: readonly string[]}, name: string, route: string, enabled: boolean) {
  return useQuery({queryKey: ['policy-center', name, session.organizationId, session.roles.join(',')], queryFn: ({signal}) => apiGet(route, {schema: loose, signal}), enabled, staleTime: 30_000});
}

function CellView({cell}: {cell: Cell}) {
  if (cell.check !== undefined) return <span className={`pc-check${cell.check ? ' is-on' : ''}`} title={cell.t}>{cell.check ? <Icon name="check" size={12} /> : <Icon name="minus" size={12} />}<span className="pc-sr">{cell.t}</span></span>;
  if (cell.tone) return <span className={`pc-tag pc-tag--${cell.tone}`}>{cell.t}</span>;
  return <span style={{fontWeight: cell.bold ? 600 : 400}}>{cell.t}</span>;
}

function SectionView({section}: {section: Section}) {
  return (
    <section className="pc-sec"><div className="pc-sec__t">{section.title}</div>
      {section.kind === 'chips' ? <div className="pc-chips">{section.items.map(item => <span key={item}>{item}</span>)}</div> : null}
      {section.kind === 'kv' ? <div className="pc-kv">{section.rows.map(row => <div key={row.k}><span>{row.k}</span><span>{row.v}</span></div>)}</div> : null}
      {section.kind === 'table' ? (
        <div className="pc-table" style={{['--cols' as string]: section.head.length}}><div className="pc-tr pc-tr--h">{section.head.map(head => <span key={head}>{head}</span>)}</div>
          {section.rows.map((row, index) => <div key={index} className="pc-tr">{row.map((cell, i) => <span key={i}><CellView cell={cell} /></span>)}</div>)}
          {section.rows.length === 0 ? <div className="pc-tr"><span className="pr-muted">Không có dòng nào.</span></div> : null}</div>
      ) : null}
      {section.kind === 'timeline' ? (
        <div className="pc-tl"><div className="pc-tl__bar"><span style={{width: `${section.position * 100}%`}} /><i style={{left: `${section.position * 100}%`}} /></div>
          <div className="pc-tl__lbl"><span>effective_from {section.from}</span><span>hôm nay</span><span>effective_until {section.until}</span></div></div>
      ) : null}
      {'note' in section && section.note ? <div className="pc-note">{section.note}</div> : null}
    </section>
  );
}

export function PoliciesPage() {
  const {session} = useSession();
  const [params] = useSearchParams();
  const [sel, setSel] = useState<string>(() => (POLICY_KEYS.includes(params.get('policy') ?? '') ? params.get('policy')! : 'access'));
  const [tab, setTab] = useState<Tab>('struct');
  const [toast, setToast] = useState('');
  useAutoDismiss(toast, setToast, '');
  const access = useQuery({queryKey: ['policy-center', 'access', session.organizationId, session.roles.join(',')], queryFn: ({signal}) => getAccessPolicies(signal), staleTime: 30_000});
  const key = (sel.startsWith('access') ? 'access' : sel) as PolicyKey;
  const on = (k: PolicyKey) => key === k;
  const m04 = [useRoute(session, 'm04-policies', routes.normalizationPolicies, on('m04')), useRoute(session, 'm04-assign', routes.normalizationAssignments, on('m04'))] as const;
  const m05 = [useRoute(session, 'm05-policies', routes.resolutionPolicies, on('m05')), useRoute(session, 'm05-assign', routes.resolutionAssignments, on('m05')), useRoute(session, 'm05-promo', routes.resolutionPromotions, on('m05')), useRoute(session, 'm05-gold', routes.resolutionGoldFixtures, on('m05'))] as const;
  const m06 = useRoute(session, 'm06', routes.semanticSummary, on('m06'));
  const m07 = useRoute(session, 'm07', routes.chunkingReadiness, on('m07'));
  const m08 = useRoute(session, 'm08', routes.qualityReadiness, on('m08'));

  const accessList = access.data ? accessDocs(access.data, access.dataUpdatedAt) : [];
  const accessSel = accessList.find(entry => sel === `access:${entry.item.policy_id}`) ?? accessList[0];
  const current = key === 'm04' ? m04 : key === 'm05' ? m05 : key === 'm06' ? [m06] : key === 'm07' ? [m07] : key === 'm08' ? [m08] : key === 'access' ? [access] : [];
  const failing = current.find(query => query.error);
  const failure = failing ? failureOf(failing.error) : null;
  const loading = key !== 'ret' && current.some(query => query.isPending && query.fetchStatus !== 'idle');

  let doc: PolicyDoc | null = null;
  if (key === 'access') doc = accessSel?.doc ?? null;
  else if (key === 'm04' && m04.every(query => query.data)) {
    const items = listItems(m04[0].data);
    doc = genericDoc('m04', nameOf(headOf(items), 'M04 · Chuẩn hóa'), [{title: 'Policy version', value: items}, {title: 'Assignment', value: listItems(m04[1].data)}], headOf(items));
  } else if (key === 'm05' && m05.every(query => query.data)) {
    const items = listItems(m05[0].data);
    doc = genericDoc('m05', nameOf(headOf(items), 'M05 · Entity Resolution'), [{title: 'Policy version', value: items}, {title: 'Assignment', value: listItems(m05[1].data)}, {title: 'Promotions', value: listItems(m05[2].data)}, {title: 'Gold fixtures', value: listItems(m05[3].data)}], headOf(items));
  } else if (key === 'm06' && m06.data) {
    const policy = (m06.data as Record<string, unknown>).policy;
    doc = policy ? genericDoc('m06', 'M06 · Ngữ nghĩa', [{title: 'Policy', value: policy}], policy) : null;
  } else if (key === 'm07' && m07.data) {
    const policy = (m07.data as Record<string, unknown>).policy;
    doc = policy ? genericDoc('m07', 'M07 · Chunking', [{title: 'Policy', value: policy}], policy) : null;
  } else if (key === 'm08' && m08.data) {
    const bundle = (m08.data as Record<string, unknown>).bundle as Record<string, unknown> | null | undefined;
    doc = bundle ? genericDoc('m08', 'M08 · Quality bundle', [{title: 'Bundle', value: {...bundle, rules: Array.isArray(bundle.rules) ? `${bundle.rules.length} rule` : bundle.rules}}], bundle) : null;
  }
  const empty = !failure && !loading && key !== 'ret' && !doc && current.every(query => query.data || query.fetchStatus === 'idle');
  const copy = () => {
    if (!doc) return;
    try { void navigator.clipboard?.writeText(doc.json); } catch { /* clipboard may be blocked */ }
    setToast('Đã sao chép JSON');
  };
  const pick = (next: string) => { setSel(next); setTab('struct'); };

  return (
    <div className="en pc">
      <PageHeader overline="L5-M06 · Governance Policy" title="Policy Center" description="Quản trị policy ở Control Plane; việc thực thi nằm tại Layer 2/3/4"
        live={<LiveIndicator updatedAt={access.dataUpdatedAt} refreshing={access.isFetching} onRefresh={() => void access.refetch()} />} />
      <div role="note" className="pr-note pr-note--info"><Icon name="info" size={16} /><span>Phiên bản hiện tại: chỉ đọc. Policy là bất biến, có version và checksum.</span></div>
      <div className="pc-grid">
        <nav className="en-card pc-nav" aria-label="Danh mục policy">
          {GROUPS.map(group => (
            <div key={group.title} className="pc-nav__g"><div className="pc-nav__t">{group.title}</div>
              {group.items.flatMap(item => {
                if (item.key === 'access' && accessList.length > 0) return accessList.map(entry => ({id: `access:${entry.item.policy_id}`, name: entry.item.policy_id, module: item.module, state: entry.item.state, active: accessSel?.item.policy_id === entry.item.policy_id && key === 'access'}));
                return [{id: item.key, name: item.name, module: item.module, state: item.key === 'ret' ? 'NGOÀI PHẠM VI' : '', active: key === item.key}];
              }).map(entry => (
                <button key={entry.id} type="button" aria-current={entry.active ? 'true' : undefined} className={entry.active ? 'is-on' : undefined} onClick={() => pick(entry.id)}>
                  <span>{entry.name}</span><span>{entry.module}{entry.state ? <span className={`pc-st pc-st--${entry.state === 'NGOÀI PHẠM VI' ? 'neutral' : STATE_TONE(entry.state)}`}>{entry.state}</span> : null}</span></button>
              ))}
            </div>
          ))}
        </nav>

        <div className="pc-main">
          {key === 'ret' ? (
            <section className="en-card en-pad"><NotConfiguredState title="Retention / legal hold nằm ngoài phạm vi khóa luận" hint="Chính sách lưu trữ và legal hold của Layer 3 không thuộc phạm vi đề tài nên Control Plane chưa quản trị mục này." code="L3_RETENTION_OUT_OF_SCOPE" /></section>
          ) : null}
          {loading ? <div className="en-skel" aria-hidden="true"><div className="dp-skeleton" style={{height: 72}} /><div className="dp-skeleton" style={{height: 260}} /></div> : null}
          {failure ? (
            <section className="en-card en-pad"><NotConfiguredState title={failure.kind === 'forbidden' ? 'Bạn không có quyền xem policy này' : failure.kind === 'error' ? 'Không tải được policy' : 'Nguồn policy chưa bật'} code={failure.code} /><span className="pr-muted">Các nhóm policy khác vẫn xem được.</span></section>
          ) : null}
          {empty ? <section className="en-card en-pad"><NotConfiguredState title="Chưa có policy để hiển thị" hint="Nguồn đã phản hồi nhưng chưa có policy hiện hành (ví dụ chưa ghim policy M07 hoặc chưa có bundle M08)." code="POLICY_NOT_PINNED" /></section> : null}
          {doc && !loading ? (
            <div className="en-card pc-doc">
              <header className="pc-head"><div className="pc-head__t"><h2>{doc.name}</h2><span className="pc-ver">{doc.version}</span><span className={`pc-st pc-st--${STATE_TONE(doc.state)}`}>{doc.state}</span></div>
                <div className="pc-head__m">{doc.checksum ? <span>checksum <IdChip value={doc.checksum} /></span> : null}<span>nguồn <b>{doc.source}</b></span><span>{doc.module}</span></div></header>
              <div role="tablist" aria-label="Policy" className="qr-tabs">{([['struct', 'Cấu trúc'], ['json', 'JSON'], ['enf', 'Nơi thực thi']] as [Tab, string][]).map(([id, label]) => <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'is-on' : undefined} onClick={() => setTab(id)}>{label}</button>)}</div>
              {tab === 'struct' ? <div className="pc-secs">{doc.sections.map((section, index) => <SectionView key={`${section.title}-${index}`} section={section} />)}</div> : null}
              {tab === 'json' ? (
                <section className="pc-sec"><div className="pc-json__head"><span>Nội dung policy</span><span className="pr-muted">chỉ đọc · đã sanitize</span><span style={{flex: 1}} /><button type="button" className="dp-btn dp-btn--sm" onClick={copy}><Icon name="copy" size={13} />Sao chép JSON</button></div><pre className="pc-pre">{doc.json}</pre></section>
              ) : null}
              {tab === 'enf' ? (
                <section className="pc-sec"><div className="pc-sec__t">Enforcement point</div>
                  {ENFORCEMENT[key as Exclude<PolicyKey, 'ret'>].map(point => <div key={point.code} className="pc-enf"><span>{point.code}</span><span><b>{point.name}</b><span>{point.how}</span></span></div>)}
                  <div className="pc-note">Control Plane (Layer 5) chỉ lưu và hiển thị policy; không tự thực thi.</div></section>
              ) : null}
            </div>
          ) : null}
        </div>
      </div>
      {toast ? <div role="status" className="pr-toast"><Icon name="check" size={14} />{toast}<button type="button" className="dp-btn dp-btn--sm" onClick={() => setToast('')}>Đóng</button></div> : null}
    </div>
  );
}
