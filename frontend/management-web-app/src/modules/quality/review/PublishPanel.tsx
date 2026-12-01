import {useMutation, useQuery, useQueryClient} from '@tanstack/react-query';
import {Modal} from 'antd';
import {useState, type ReactNode} from 'react';
import {Link} from 'react-router-dom';
import {isApiError} from '../../../shared/api';
import {COMMAND_ROLES} from '../../../shared/api/session';
import {useSession} from '../../../shared/api/SessionProvider';
import {Icon} from '../../../shared/ui/Icon';
import {fmt, publishReadiness, startPublish, type Unpublished} from './review.model';

/** Deciding is not publishing: says what Knowledge Query cannot see yet and runs M08 from here. */
export function PublishPanel({decided, total, unpublished}: {decided: number; total: number; unpublished: Unpublished[] | undefined}) {
  const {session, can} = useSession();
  const client = useQueryClient();
  const [confirm, setConfirm] = useState(false);
  const [error, setError] = useState('');
  const readiness = useQuery(publishReadiness(session));
  const items = readiness.data?.items ?? [];
  const rows = unpublished ?? [];
  const sum = (key: 'approved' | 'rejected' | 'applying' | 'failed') => rows.reduce((value, row) => value + row[key], 0);
  const ready = sum('approved') + sum('rejected');
  const applying = sum('applying');
  const failed = sum('failed');
  const runs = items.filter(item => rows.some(row => row.root_run_id === item.root_run_id && row.approved + row.rejected > 0));
  const runnable = runs.filter(item => item.ready);
  const running = items.find(item => item.progress?.state === 'RUNNING' || item.blocking_reason === 'QUALITY_STARTED');
  const lastError = runs.find(item => item.progress?.state === 'FAILED')?.progress?.error;
  const blocked = !can(COMMAND_ROLES.stageStart) ? 'Requires OPERATOR role to run quality review.'
    : applying > 0 ? 'Wait until decisions are applied to semantic enrichment.'
      : readiness.data && ready > 0 && runnable.length === 0 ? `Run not ready${runs[0]?.blocking_reason ? ` (${runs[0].blocking_reason})` : ''}.`
        : '';
  const start = useMutation({
    mutationFn: () => startPublish(runnable.map(item => item.run_id)),
    onSuccess: () => {
      setConfirm(false);
      setError('');
      void client.invalidateQueries({queryKey: ['quality', 'review']});
    },
    onError: cause => {
      setConfirm(false);
      setError(isApiError(cause) ? `Could not run quality review: ${cause.message} (${cause.code})` : 'Could not send the quality review command.');
    },
  });
  const progressLink = <Link className="dp-btn dp-btn--sm" to="/pipeline/stages">View progress<Icon name="arrow" size={13} /></Link>;

  let tone = 'running';
  let message: ReactNode;
  let action: ReactNode = null;
  if (running) {
    message = <><b>Publishing: quality review is running{running.progress ? ` · ${Math.round(running.progress.percent)}%` : ''}</b> · Knowledge query sees the results once quality review finishes and the Data Catalog shows the knowledge store as CURRENT.</>;
    action = progressLink;
  } else if (unpublished === undefined) {
    message = <>Decisions only take effect in Knowledge Query after quality review is rerun.</>;
    action = progressLink;
  } else if (ready + applying + failed === 0) {
    message = <><b>No decisions awaiting publication.</b> {decided > 0 ? <>Earlier decisions have been picked up by quality review. <Link to="/catalog">View manifest in Data Catalog</Link></> : 'Review one or more items, then publish once.'}</>;
  } else {
    tone = 'warning';
    message = <>
      <b>{fmt(ready + applying + failed)} decisions not yet published</b> · not yet visible to Knowledge Query.
      {applying > 0 ? ` Applying: ${fmt(applying)}.` : ''}
      {failed > 0 ? ` Apply failed: ${fmt(failed)} (open that item and click Reconcile).` : ''}
      {blocked ? ` ${blocked}` : ''}
      {lastError ? ` Last quality review run failed: ${lastError}` : ''}
    </>;
    action = <button type="button" className="dp-btn dp-btn--sm dp-btn--primary" disabled={Boolean(blocked) || runnable.length === 0 || start.isPending} onClick={() => setConfirm(true)}><Icon name="play" size={13} />{start.isPending ? 'Sending…' : 'Publish (run quality review)'}</button>;
  }

  return (
    <>
      <div role="note" aria-label="Publish decisions" className={`pr-note pr-note--${tone}`}>
        <Icon name={tone === 'warning' ? 'tri' : 'info'} size={16} />
        <span>{message}</span>
        <span className="rv-publish__side pr-push"><span className="pr-muted">Decided {fmt(decided)}/{fmt(total)}</span>{action}</span>
      </div>
      {error ? <div role="alert" className="pr-note pr-note--warning"><Icon name="alert" size={16} /><span>{error}</span></div> : null}
      <Modal open={confirm} centered width={480} destroyOnHidden title="Publish approved decisions?" okText="Run quality review" cancelText="Cancel" confirmLoading={start.isPending} onOk={() => start.mutate()} onCancel={() => setConfirm(false)}>
        <p>Include in the new manifest: <b>{fmt(sum('approved'))}</b> accepted items, <b>{fmt(sum('rejected'))}</b> rejected items (not published).</p>
        <p>Quality review re-scores the whole run ({runnable.map(item => item.source_display_name ?? item.run_id.slice(0, 8)).join(', ')}) and takes a few minutes; record reading through chunking are not rerun. Finish the whole batch before running it.</p>
      </Modal>
    </>
  );
}
