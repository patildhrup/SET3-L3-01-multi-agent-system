import { cn, statusLabel } from '../../lib/utils';

const styles = {
  pending: 'bg-amber-400/10 text-amber-300 border-amber-400/25',
  running: 'bg-[#6d8cff]/12 text-[#a9bcff] border-[#6d8cff]/30',
  completed: 'bg-emerald-400/10 text-emerald-300 border-emerald-400/25',
  failed: 'bg-rose-400/10 text-rose-300 border-rose-400/25',
  idle: 'bg-[#1a2336] text-[#8a96aa] border-[#2a3650]',
  retrying: 'bg-amber-400/10 text-amber-300 border-amber-400/25',
};

const dotStyles = {
  pending: 'bg-amber-400',
  running: 'bg-[#6d8cff] animate-pulse',
  completed: 'bg-emerald-400',
  failed: 'bg-rose-400',
  idle: 'bg-[#6b7a91]',
  retrying: 'bg-amber-400 animate-pulse',
};

export default function StatusBadge({ status, className = '', showDot = true }) {
  const key = (status || 'idle').toLowerCase();
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-wide whitespace-nowrap',
        styles[key] || styles.idle,
        className
      )}
    >
      {showDot && <span className={cn('h-1.5 w-1.5 rounded-full', dotStyles[key] || dotStyles.idle)} />}
      {statusLabel(key)}
    </span>
  );
}
