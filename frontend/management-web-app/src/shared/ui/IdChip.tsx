import {useState} from 'react';
import {Icon} from './Icon';
import './ui.css';

/** Mono id, middle-truncated (3f2a9c1e…8b90), full value in the tooltip, copy on hover. */
export function IdChip({value, head = 8, tail = 4}: {value: string; head?: number; tail?: number}) {
  const [copied, setCopied] = useState(false);
  const short = value.length > head + tail + 1 ? `${value.slice(0, head)}…${value.slice(-tail)}` : value;
  const copy = async () => {
    try {
      await navigator.clipboard?.writeText(value);
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    } catch {
      // Clipboard blocked: the full value stays readable in the tooltip.
    }
  };
  return (
    <span className="dp-idchip" title={value}>
      <span>{short}</span>
      <button type="button" className="dp-idchip__copy" aria-label={copied ? 'Đã sao chép' : `Sao chép ${value}`} onClick={copy}>
        <Icon name={copied ? 'ok' : 'clip'} size={11} />
      </button>
    </span>
  );
}
