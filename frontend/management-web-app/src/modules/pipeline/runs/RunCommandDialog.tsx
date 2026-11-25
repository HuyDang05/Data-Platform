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
    retry: {tone: 'running', icon: 'refresh', title: 'Retry — tạo attempt mới?', body: 'Tạo attempt mới từ cùng manifest, tái sử dụng kết quả đã commit (REUSE_COMMITTED).', mode: 'REUSE_COMMITTED', warn: '', ok: 'Retry'},
    restart: {tone: 'warning', icon: 'play', title: 'Restart — chạy lại từ đầu?', body: 'Chạy lại từ đầu (FROM_SCRATCH, L2-M01-OPERATOR-FRESH-RESTART). Kết quả đã commit của các attempt trước sẽ không được tái sử dụng.', mode: 'FROM_SCRATCH', warn: `Chạy lại từ đầu sẽ xử lý lại toàn bộ ${assetCount} asset và phát sinh lại chi phí tính toán, gọi mô hình và embedding.`, ok: 'Restart từ đầu'},
    delete: {tone: 'danger', icon: 'alert', title: 'Xóa lineage?', body: `Xóa toàn bộ ${attemptCount} attempt của lineage “${sourceName}”. Thao tác không thể hoàn tác; manifest và dữ liệu nguồn ở Layer 1 không bị ảnh hưởng.`, mode: '', warn: '', ok: 'Xóa lineage'},
  }[command];
  return (
    <Modal open centered width={520} closable={false} destroyOnHidden title={null} onCancel={onClose}
      footer={(
        <div className="pr-dlg__foot">
          <button type="button" className="dp-btn" onClick={onClose}>Hủy</button>
          <button type="button" className={`dp-btn ${command === 'delete' ? 'pr-btn-danger' : 'dp-btn--primary'}`} disabled={pending || (command === 'delete' && !confirmDelete)} onClick={onConfirm}>{pending ? 'Đang gửi…' : cfg.ok}</button>
        </div>
      )}>
      <div className="pr-dlg" role="alertdialog" aria-label={cfg.title}>
        <span className="pr-dlg__title"><span className={`pr-dlg__icon pr-dlg__icon--${cfg.tone}`}><Icon name={cfg.icon as IconName} size={16} /></span><b>{cfg.title}</b></span>
        <span className="pr-dlg__body">{cfg.body}</span>
        <span className="pr-dlg__meta">Run <IdChip value={runId} />{cfg.mode ? <span className="pr-chip">{cfg.mode}</span> : null}</span>
        {cfg.warn ? <div role="note" className="pr-note pr-note--warning"><Icon name="tri" size={16} /><span>{cfg.warn}</span></div> : null}
        {command === 'delete' ? (
          <label className="pr-dlg__confirm">
            <span>Gõ lại 8 ký tự đầu của run_id (<code>{id8}</code>) để xác nhận</span>
            <input value={typed} onChange={event => setTyped(event.target.value)} aria-label="Xác nhận run_id" autoComplete="off" spellCheck={false} className={typed && !confirmDelete ? 'is-bad' : ''} />
          </label>
        ) : null}
        <div role="note" className="pr-note pr-note--running"><Icon name="info" size={16} /><span>Nếu nguồn đã đổi, hãy discover và publish manifest mới ở Layer 1 thay vì replay manifest cũ.</span></div>
      </div>
    </Modal>
  );
}
