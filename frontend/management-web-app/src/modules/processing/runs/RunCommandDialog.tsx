import {Modal} from 'antd';
import {useState} from 'react';
import {Icon, type IconName} from '../../../shared/ui/Icon';
import {IdChip} from '../../../shared/ui/IdChip';

export interface RunCommandDialogProps {
  command: 'retry' | 'restart' | 'delete';
  runId: string;
  sourceName: string;
  assetCount: number;
  attemptCount: number;
  pending: boolean;
  onClose: () => void;
  onConfirm: () => void;
}

/** Retry / Restart / Delete-lineage confirmation (Processing Runs + Run detail share it). */
export function RunCommandDialog({command, runId, sourceName, assetCount, attemptCount, pending, onClose, onConfirm}: RunCommandDialogProps) {
  const [typed, setTyped] = useState('');
  const id8 = runId.slice(0, 8);
  const confirmDelete = command === 'delete' && typed.trim() === id8;
  const cfg = {
    retry: {tone: 'running', icon: 'refresh', title: 'Retry — create a new attempt?', body: 'Creates a new attempt from the same manifest, reusing committed results (REUSE_COMMITTED).', mode: 'REUSE_COMMITTED', warn: '', ok: 'Retry'},
    restart: {tone: 'warning', icon: 'play', title: 'Restart from scratch?', body: 'Reruns the whole pipeline from scratch. Committed results of earlier attempts are not reused.', mode: 'FROM_SCRATCH', warn: `Restarting from scratch reprocesses all ${assetCount} assets and re-incurs compute, model and embedding costs.`, ok: 'Restart from scratch'},
    delete: {tone: 'danger', icon: 'alert', title: 'Delete lineage?', body: `Delete all ${attemptCount} attempts of lineage “${sourceName}”. This cannot be undone; the manifest and ingested source data are not affected.`, mode: '', warn: '', ok: 'Delete lineage'},
  }[command];
  return (
    <Modal open centered width={520} closable={false} destroyOnHidden title={null} onCancel={onClose}
      footer={(
        <div className="pr-dlg__foot">
          <button type="button" className="dp-btn" onClick={onClose}>Cancel</button>
          <button type="button" className={`dp-btn ${command === 'delete' ? 'pr-btn-danger' : 'dp-btn--primary'}`} disabled={pending || (command === 'delete' && !confirmDelete)} onClick={onConfirm}>{pending ? 'Sending…' : cfg.ok}</button>
        </div>
      )}>
      <div className="pr-dlg" role="alertdialog" aria-label={cfg.title}>
        <span className="pr-dlg__title"><span className={`pr-dlg__icon pr-dlg__icon--${cfg.tone}`}><Icon name={cfg.icon as IconName} size={16} /></span><b>{cfg.title}</b></span>
        <span className="pr-dlg__body">{cfg.body}</span>
        <span className="pr-dlg__meta">Run <IdChip value={runId} />{cfg.mode ? <span className="pr-chip">{cfg.mode}</span> : null}</span>
        {cfg.warn ? <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span>{cfg.warn}</span></div> : null}
        {command === 'delete' ? (
          <label className="pr-dlg__confirm">
            <span>Type the first 8 characters of the run_id (<code>{id8}</code>) to confirm</span>
            <input value={typed} onChange={event => setTyped(event.target.value)} aria-label="Confirm run_id" autoComplete="off" spellCheck={false} className={typed && !confirmDelete ? 'is-bad' : ''} />
          </label>
        ) : null}
        <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span>If the source changed, run discovery and publish a new manifest instead of replaying the old one.</span></div>
      </div>
    </Modal>
  );
}
