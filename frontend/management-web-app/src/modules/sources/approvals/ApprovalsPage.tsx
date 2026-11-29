import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Modal} from 'antd';
import {useState, type ReactNode} from 'react';
import {Link, useNavigate, useParams} from 'react-router-dom';
import {apiRequest, COMMAND_ROLES, isApiError, routes} from '../../../shared/api';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';
import {LiveIndicator, PageHeader} from '../../../shared/ui/PageHeader';
import {StatusBadge} from '../../../shared/ui/StatusBadge';
import {shortId} from '../../../app/shell/navigation';
import {pickLayer2Run, detailQueries} from '../detail/detailModel';
import {sourceListQuery} from '../sourcesModel';
import {assetSubtitle, assetTitle, KIND_LABEL, reasonText} from '../assets/assetsModel';
import {
  approvalQueries, describeFailure, eligibilityCounts, ELIGIBILITY, ELIGIBILITY_VARIANT, formatStamp, GATE_LABEL, GATE_VARIANT, GROUPS, groupCounts,
  groupOf, isHitlPending, nextManifestVersion, receiptSchema, relativeTime, STATE_LABEL, wasClassified, candidateDetailSchema,
  type CandidateAsset, type CandidateDetail, type CandidateSummary, type GroupKey, type PublishReceipt,
} from './approvalsModel';
import './approvals.css';

type Dialog = null | 'publish' | 'reject' | 'changes';
type Failure = {message: string; conflict: boolean} | null;

export function ApprovalsPage() {
  const {candidateId} = useParams();
  const navigate = useNavigate();
  const {session, can} = useSession();
  const client = useQueryClient();
  const list = useQuery(approvalQueries.list(session));
  const sourcesQuery = useQuery(sourceListQuery(session));
  const [tab, setTab] = useState<GroupKey | null>(null);
  const [now] = useState(() => Date.now());

  const items = [...(list.data?.items ?? [])].sort((a, b) => String(b.created_at ?? '').localeCompare(String(a.created_at ?? '')));
  const counts = groupCounts(items);
  const selectedSummary = items.find(item => item.candidate_id === candidateId) ?? null;
  const activeTab: GroupKey = tab ?? (selectedSummary ? groupOf(selectedSummary.state) : counts.pending > 0 || items.length === 0 ? 'pending' : counts.approved > 0 ? 'approved' : 'published');
  const shown = items.filter(item => groupOf(item.state) === activeTab);
  const sources = new Map((sourcesQuery.data?.items ?? []).map(source => [source.source_id, source]));
  const sourceName = (id: string) => sources.get(id)?.display_name ?? `${id.slice(0, 8)}…`;

  const detail = useQuery({...approvalQueries.detail(session, candidateId ?? ''), enabled: Boolean(candidateId)});
  const reload = () => { void client.invalidateQueries({queryKey: ['candidates']}); void client.invalidateQueries({queryKey: ['manifests']}); };

  return (
    <div className="ap">
      <PageHeader
        overline="L5-M02 · Source & Connector"
        title="Duyệt & Publish"
        description="Phê duyệt candidate do discovery tạo, rồi publish thành manifest bàn giao cho Layer 2."
        live={<LiveIndicator updatedAt={list.dataUpdatedAt} refreshing={list.isFetching} onRefresh={() => void list.refetch()} />}
      />
      <div className="ap__split">
        <aside aria-label="Danh sách candidate" className="ap__list">
          <div role="tablist" className="ap__tabs">
            {GROUPS.map(group => (
              <button key={group.key} type="button" role="tab" aria-selected={activeTab === group.key} className={activeTab === group.key ? 'is-on' : ''} onClick={() => setTab(group.key)}>
                <span>{group.label}</span><span className="ap__n">{counts[group.key]}</span>
              </button>
            ))}
          </div>
          <div className="ap__items">
            {list.isPending ? <div style={{padding: 12}}><div className="dp-skeleton" style={{height: 56, marginBottom: 8}} /><div className="dp-skeleton" style={{height: 56}} /></div> : null}
            {list.isError ? (
              <div role="alert" className="ap__none"><Icon name="alert" size={16} /><span>Không tải được danh sách candidate ({isApiError(list.error) ? list.error.code : 'CANDIDATES_FETCH_FAILED'}).</span><button type="button" className="dp-btn dp-btn--sm" onClick={() => void list.refetch()}>Thử lại</button></div>
            ) : null}
            {shown.map(item => (
              <div key={item.candidate_id} role="button" tabIndex={0} aria-pressed={item.candidate_id === candidateId} className={`ap__item${item.candidate_id === candidateId ? ' is-sel' : ''}`} onClick={() => void navigate(`/sources/approvals/${item.candidate_id}`)} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); void navigate(`/sources/approvals/${item.candidate_id}`); } }}>
                <span className="ap__item-top"><strong>{sourceName(item.source_id)}</strong><StatusBadge code={item.state} label={STATE_LABEL[item.state]} size="sm" /></span>
                <span className="ap__item-mid"><code>{shortId(item.candidate_id)}</code><span className={item.change_type === 'BREAKING' ? 'is-breaking' : ''}>{item.change_type === 'BREAKING' ? <Icon name="tri" size={11} /> : null}{item.change_type ?? '—'}</span></span>
                <span className="ap__item-bot">{item.created_at ? relativeTime(item.created_at, now) : '—'}{item.publication_blockers.length > 0 ? ` · ${item.publication_blockers.join(', ')}` : ''}</span>
              </div>
            ))}
            {list.isSuccess && shown.length === 0 ? <div className="ap__none">Không có candidate trong nhóm này</div> : null}
          </div>
        </aside>

        <section aria-label="Chi tiết candidate" className="ap__detail">
          {!candidateId ? <div className="ap__empty">Chọn một candidate để xem chi tiết</div> : null}
          {candidateId && detail.isPending ? <div className="dp-skeleton" style={{height: 280, margin: 16}} /> : null}
          {candidateId && detail.isError ? (
            <div role="alert" className="ap__empty">
              <strong>{isApiError(detail.error) && detail.error.status === 404 ? 'Không tìm thấy candidate' : 'Không tải được candidate'}</strong>
              <code>{isApiError(detail.error) ? `${detail.error.code}${detail.error.status ? ` · HTTP ${detail.error.status}` : ''}` : 'CANDIDATE_FETCH_FAILED'}</code>
              <button type="button" className="dp-btn" onClick={() => void detail.refetch()}>Thử lại</button>
            </div>
          ) : null}
          {candidateId && detail.data ? <CandidateDetailView key={detail.data.candidate_id} candidate={detail.data} sourceName={sourceName(detail.data.source_id)} canDecide={can(COMMAND_ROLES.candidateDecision)} onChanged={reload} /> : null}
        </section>
      </div>
    </div>
  );
}

function CandidateDetailView({candidate, sourceName, canDecide, onChanged}: {candidate: CandidateDetail; sourceName: string; canDecide: boolean; onChanged: () => void}) {
  const {session} = useSession();
  const client = useQueryClient();
  const [reason, setReason] = useState('');
  const [failure, setFailure] = useState<Failure>(null);
  const [dialog, setDialog] = useState<Dialog>(null);
  const [receipt, setReceipt] = useState<PublishReceipt | null>(null);
  const [review, setReview] = useState<{assetId: string; decision: 'ELIGIBLE' | 'OUT_OF_SCOPE'; reason: string} | null>(null);

  const counts = eligibilityCounts(candidate.assets);
  const pending = candidate.assets.filter(isHitlPending);
  const ownerBlocked = candidate.publication_blockers.includes('BUSINESS_OWNER_REQUIRED');
  const decidable = ['READY', 'PENDING_APPROVAL'].includes(candidate.state);
  const approvable = candidate.allowed_actions.includes('APPROVE') && canDecide;
  const publishable = candidate.state === 'APPROVED' && candidate.allowed_actions.includes('PUBLISH') && canDecide && !ownerBlocked;

  const manifests = useQuery({...approvalQueries.manifests(session, candidate.source_id), enabled: candidate.state === 'PUBLISHED'});
  const layer2 = useQuery({...detailQueries.layer2Runs(session), enabled: candidate.state === 'PUBLISHED'});
  const published = (manifests.data?.items ?? []).find(item => item.candidate_id === candidate.candidate_id) ?? null;
  const manifestId = receipt?.manifest_id ?? published?.manifest_id;
  const l2 = candidate.state === 'PUBLISHED' ? pickLayer2Run(layer2.data?.items ?? [], candidate.source_id, manifestId) : null;

  const fail = (error: unknown) => setFailure(isApiError(error) ? describeFailure(error.code, error.status) : {message: 'Không kết nối được Management API.', conflict: false});
  const settle = () => { setFailure(null); void client.invalidateQueries({queryKey: ['candidates']}); onChanged(); };

  const reviewMutation = useMutation({
    mutationFn: (input: {assetId: string; decision: 'ELIGIBLE' | 'OUT_OF_SCOPE'; reason: string}) =>
      apiRequest(routes.candidateAssetReview(candidate.candidate_id, input.assetId), {method: 'POST', schema: candidateDetailSchema, body: {decision: input.decision, reason: input.reason, expected_version: candidate.decision_version}}),
    onSuccess: result => { client.setQueryData(approvalQueries.detail(session, candidate.candidate_id).queryKey, result.data); setReview(null); settle(); },
    onError: fail,
  });
  const decide = useMutation({
    mutationFn: (action: 'approve' | 'reject' | 'request-changes') =>
      apiRequest(routes.candidateAction(candidate.candidate_id, action), {method: 'POST', schema: candidateDetailSchema, body: {reason: reason.trim(), expected_version: candidate.decision_version}}),
    onSuccess: result => { client.setQueryData(approvalQueries.detail(session, candidate.candidate_id).queryKey, result.data); setDialog(null); setReason(''); settle(); },
    onError: error => { setDialog(null); fail(error); },
  });
  const publish = useMutation({
    mutationFn: () => apiRequest(routes.candidateAction(candidate.candidate_id, 'publish'), {method: 'POST', schema: receiptSchema, idempotent: true, body: {reason: reason.trim() || 'Publish manifest', expected_version: candidate.expected_manifest_version}}),
    onSuccess: result => { setReceipt(result.data); setDialog(null); setReason(''); settle(); },
    onError: error => { setDialog(null); fail(error); },
  });
  const busy = reviewMutation.isPending || decide.isPending || publish.isPending;
  const reasonOk = reason.trim().length > 0;

  const rows: {k: string; node: ReactNode}[] = receipt || published ? [
    ...(receipt?.receipt_id ? [{k: 'receipt_id', node: <IdChip value={receipt.receipt_id} head={12} />}] : []),
    {k: 'manifest_id', node: <IdChip value={(receipt?.manifest_id ?? published?.manifest_id) as string} head={12} />},
    {k: 'manifest_version', node: `v${receipt?.manifest_version ?? published?.manifest_version}`},
    {k: 'published_at', node: formatStamp(receipt?.published_at ?? published?.published_at)},
    ...((receipt?.handoff?.integrity_checksum ?? published?.checksum) ? [{k: 'integrity_checksum', node: <IdChip value={(receipt?.handoff?.integrity_checksum ?? published?.checksum) as string} head={12} />}] : []),
    ...((receipt?.handoff?.delivery_state ?? published?.handoff_state) ? [{k: 'delivery_state', node: <StatusBadge code={(receipt?.handoff?.delivery_state ?? published?.handoff_state) as string} size="sm" />}] : []),
  ] : [];

  return (
    <>
      <div className="ap__scroll">
        <div className="ap__head">
          <h2>Candidate<IdChip value={candidate.candidate_id} /><span aria-hidden="true">·</span>{sourceName}</h2>
          <div className="ap__meta">
            <StatusBadge code={candidate.state} label={STATE_LABEL[candidate.state]} size="sm" />
            <span className={`ap__chip${candidate.change_type === 'BREAKING' ? ' is-breaking' : ''}`}>{candidate.change_type === 'BREAKING' ? <Icon name="tri" size={11} /> : null}{candidate.change_type ?? '—'}</span>
            {candidate.publication_gate ? <StatusBadge code={candidate.publication_gate} label={GATE_LABEL[candidate.publication_gate] ?? candidate.publication_gate} variant={GATE_VARIANT[candidate.publication_gate]} size="sm" /> : null}
            <span className="ap__faint">decision_version <b>{candidate.decision_version}</b></span>
            <span className="ap__faint">expected_manifest <b>v{candidate.expected_manifest_version}</b></span>
          </div>
        </div>

        {failure ? (
          <div role="alert" className={`ap__alert ${failure.conflict ? 'ap__alert--conflict' : 'ap__alert--danger'}`}>
            <Icon name="alert" size={16} />
            <span>{failure.conflict ? <><b>Candidate đã thay đổi bởi người khác</b> — tải lại để xem phiên bản mới. <code>409 · decision_version đã đổi</code></> : failure.message}</span>
            {failure.conflict ? <button type="button" className="dp-btn dp-btn--sm" onClick={() => { setFailure(null); void client.invalidateQueries({queryKey: ['candidates']}); }}>Tải lại</button> : null}
          </div>
        ) : null}

        {rows.length > 0 ? (
          <div className="ap__receipt">
            <div className="ap__receipt-head"><span><Icon name="ok" size={14} />Biên nhận publish</span>{receipt ? <span className="ap__faint">replayed: {String(receipt.replayed ?? false)}</span> : null}</div>
            {rows.map(row => <div key={row.k} className="ap__kv"><code>{row.k}</code><span>{row.node}</span></div>)}
            <div className="ap__receipt-foot"><Link to={l2 ? `/pipeline/runs/${l2.run_id}` : '/pipeline/runs'}>Theo dõi Processing Run</Link></div>
          </div>
        ) : null}

        <div role="note" className="ap__note">
          <Icon name="info" size={16} />
          <span>Quyết định bên dưới áp dụng cho toàn bộ candidate. Phê duyệt cho phép publish <b>{counts.ELIGIBLE ?? 0}</b> asset ELIGIBLE; <b>{counts.OUT_OF_SCOPE ?? 0}</b> asset OUT_OF_SCOPE sẽ không được publish.{pending.length > 0 ? <> Còn <b>{pending.length}</b> asset NEEDS_REVIEW chờ người phân loại.</> : null}</span>
        </div>
        {ownerBlocked ? (
          <div role="note" className="ap__note ap__note--warning">
            <Icon name="tri" size={16} />
            <span><b>Không thể publish: thiếu Business owner.</b> <code>BUSINESS_OWNER_REQUIRED</code> — bổ sung owner của nguồn rồi quay lại.</span>
            <Link to={`/sources/${candidate.source_id}`}>Sửa owner →</Link>
          </div>
        ) : null}

        <div className="ap__diff">
          {([['ELIGIBLE', '✓'], ['NEEDS_REVIEW', '⚑'], ['OUT_OF_SCOPE', '–']] as const).map(([key, sym]) => (
            <div key={key} className={`ap__diff-${key}`}><span aria-hidden="true">{sym}</span><b>{counts[key] ?? 0}</b><small>{ELIGIBILITY[key]}</small></div>
          ))}
        </div>

        <div className="ap__table">
          <div className="ap__arow ap__arow--head"><span>Identity</span><span>Kind</span><span>Eligibility</span><span>Lý do</span><span>HITL</span></div>
          {candidate.assets.map(asset => (
            <AssetRow
              key={asset.asset_id}
              asset={asset}
              canReview={canDecide && decidable}
              editing={review?.assetId === asset.asset_id ? review : null}
              busy={busy}
              onOpen={decision => setReview({assetId: asset.asset_id, decision, reason: ''})}
              onChange={value => setReview(current => (current ? {...current, reason: value} : current))}
              onCancel={() => setReview(null)}
              onSubmit={() => review && reviewMutation.mutate(review)}
            />
          ))}
          {candidate.assets.length === 0 ? <div className="ap__none">Candidate không có asset.</div> : null}
        </div>
      </div>

      <div className="ap__bar">
        {decidable ? (
          <>
            <label className="ap__reason"><span>Lý do quyết định <span aria-hidden="true" className="ap__req">*</span></span><textarea rows={2} value={reason} onChange={event => setReason(event.target.value)} placeholder="Nêu căn cứ của quyết định (bắt buộc)" /></label>
            <div className="ap__actions">
              <button type="button" className="dp-btn" disabled={!canDecide || !reasonOk || busy} onClick={() => setDialog('changes')}>Yêu cầu chỉnh sửa</button>
              <button type="button" className="dp-btn dp-btn--danger" disabled={!canDecide || !reasonOk || busy} onClick={() => setDialog('reject')}>Từ chối</button>
              <button type="button" className="dp-btn dp-btn--primary" disabled={!approvable || !reasonOk || busy} title={!canDecide ? 'Cần role APPROVER hoặc DATA_STEWARD' : !candidate.allowed_actions.includes('APPROVE') ? 'Còn asset NEEDS_REVIEW chưa phân loại' : !reasonOk ? 'Nhập lý do quyết định' : undefined} onClick={() => decide.mutate('approve')}>{decide.isPending ? 'Đang lưu…' : 'Phê duyệt'}</button>
            </div>
          </>
        ) : null}
        {candidate.state === 'APPROVED' ? (
          <div className="ap__approved">
            <span>Đã phê duyệt{ownerBlocked ? <><br /><span className="ap__warn">Publish đang bị chặn bởi BUSINESS_OWNER_REQUIRED.</span></> : null}{!canDecide ? <><br /><span className="ap__warn">Cần role APPROVER hoặc DATA_STEWARD để publish.</span></> : null}</span>
            <button type="button" className="dp-btn dp-btn--primary" disabled={!publishable || busy} onClick={() => setDialog('publish')}>Publish manifest v{nextManifestVersion(candidate)}</button>
          </div>
        ) : null}
        {!decidable && candidate.state !== 'APPROVED' ? <span className="ap__faint">{candidate.state === 'PUBLISHED' ? 'Candidate đã được publish.' : `Candidate ở trạng thái ${STATE_LABEL[candidate.state] ?? candidate.state} — không còn thao tác nào.`}</span> : null}
      </div>

      <Modal
        open={dialog === 'publish'}
        title={`Publish manifest v${nextManifestVersion(candidate)}?`}
        okText="Publish"
        cancelText="Hủy"
        confirmLoading={publish.isPending}
        onOk={() => publish.mutate()}
        onCancel={() => setDialog(null)}
      >
        <p>Manifest bất biến sẽ được tạo từ {counts.ELIGIBLE ?? 0} asset ELIGIBLE. Layer 2 sẽ tự động tạo Processing Run và chạy M02 → M04.</p>
      </Modal>
      <Modal
        open={dialog === 'reject' || dialog === 'changes'}
        title={dialog === 'reject' ? 'Từ chối candidate?' : 'Yêu cầu chỉnh sửa?'}
        okText={dialog === 'reject' ? 'Từ chối' : 'Yêu cầu chỉnh sửa'}
        okButtonProps={{danger: dialog === 'reject'}}
        cancelText="Hủy"
        confirmLoading={decide.isPending}
        onOk={() => decide.mutate(dialog === 'reject' ? 'reject' : 'request-changes')}
        onCancel={() => setDialog(null)}
      >
        <p>{dialog === 'reject' ? 'Candidate sẽ bị từ chối và không thể publish.' : 'Candidate sẽ kết thúc ở trạng thái cần chỉnh sửa; cần chạy discovery mới để tạo candidate khác.'}</p>
        <p className="ap__faint">Lý do: {reason}</p>
      </Modal>
    </>
  );
}

function AssetRow({asset, canReview, editing, busy, onOpen, onChange, onCancel, onSubmit}: {
  asset: CandidateAsset; canReview: boolean; editing: {decision: 'ELIGIBLE' | 'OUT_OF_SCOPE'; reason: string} | null; busy: boolean;
  onOpen: (decision: 'ELIGIBLE' | 'OUT_OF_SCOPE') => void; onChange: (value: string) => void; onCancel: () => void; onSubmit: () => void;
}) {
  const pending = isHitlPending(asset);
  return (
    <div className="ap__asset">
      <div className="ap__arow">
        <span className="ap__ident" title={asset.identity}><b>{assetTitle(asset)}</b>{assetSubtitle(asset) ? <small>{assetSubtitle(asset)}</small> : null}</span>
        <span className="ap__kind">{KIND_LABEL[asset.kind] ?? asset.kind}</span>
        <StatusBadge code={asset.eligibility_state} label={ELIGIBILITY[asset.eligibility_state]} variant={ELIGIBILITY_VARIANT[asset.eligibility_state]} size="sm" />
        <span className="ap__reason" title={asset.eligibility_reason}>{reasonText(asset.eligibility_reason)}</span>
        <span className="ap__faint">{pending ? 'Cần phân loại' : wasClassified(asset) ? 'Đã phân loại' : 'Tự động'}</span>
      </div>
      {pending ? (
        <div className="ap__hitl">
          <span>Cần người phân loại trước khi phê duyệt.</span>
          {canReview ? (
            <>
              <button type="button" className="dp-btn dp-btn--sm" disabled={busy} onClick={() => onOpen('ELIGIBLE')}>Xác nhận đủ điều kiện</button>
              <button type="button" className="dp-btn dp-btn--sm" disabled={busy} onClick={() => onOpen('OUT_OF_SCOPE')}>Loại khỏi phạm vi</button>
            </>
          ) : <span className="ap__warn">Cần role APPROVER hoặc DATA_STEWARD.</span>}
        </div>
      ) : null}
      {editing ? (
        <div className="ap__pop" role="group" aria-label={editing.decision === 'ELIGIBLE' ? 'Xác nhận đủ điều kiện' : 'Loại khỏi phạm vi'}>
          <label><span>{editing.decision === 'ELIGIBLE' ? 'Lý do xác nhận đủ điều kiện' : 'Lý do loại khỏi phạm vi'} <span aria-hidden="true" className="ap__req">*</span></span><textarea rows={2} value={editing.reason} onChange={event => onChange(event.target.value)} placeholder="Nêu căn cứ phân loại" /></label>
          <div className="ap__pop-actions"><button type="button" className="dp-btn dp-btn--sm" onClick={onCancel}>Hủy</button><button type="button" className="dp-btn dp-btn--sm dp-btn--primary" disabled={busy || editing.reason.trim() === ''} onClick={onSubmit}>Xác nhận</button></div>
        </div>
      ) : null}
      {!pending && wasClassified(asset) ? <div className="ap__decided">Đã phân loại{asset.review?.actor ? ` bởi ${asset.review.actor}` : ''}{asset.review?.timestamp ? ` · ${formatStamp(asset.review.timestamp)}` : ''}: {ELIGIBILITY[asset.eligibility_state] ?? asset.eligibility_state}.</div> : null}
    </div>
  );
}

export type {CandidateSummary};
