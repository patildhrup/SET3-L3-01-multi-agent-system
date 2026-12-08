import { X } from 'lucide-react';
import { useEffect } from 'react';

export default function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  tone = 'danger',
  onConfirm,
  onCancel,
  busy = false,
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => { if (e.key === 'Escape') onCancel?.(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onCancel]);

  if (!open) return null;

  const confirmClass = tone === 'danger'
    ? 'bg-rose-600 hover:bg-rose-500 text-white'
    : 'bg-[#6d8cff] hover:bg-[#7c98ff] text-white';

  return (
    <div className="fixed inset-0 z-[90] flex items-center justify-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div className="absolute inset-0 bg-[#05080f]/70 backdrop-blur-sm" onClick={onCancel} />
      <div className="relative w-full max-w-md rounded-2xl border border-[#24324a] bg-[#141b2a] shadow-2xl p-6 animate-fade-slide-in">
        <button
          onClick={onCancel}
          className="absolute top-4 right-4 text-[#6b7a91] hover:text-[#eef2f8] transition-colors"
          aria-label="Close"
        >
          <X className="h-4 w-4" />
        </button>
        <h3 className="text-base font-semibold text-[#eef2f8] pr-6">{title}</h3>
        {description && <p className="text-sm text-[#9aa7bc] mt-2 leading-relaxed">{description}</p>}
        <div className="mt-6 flex items-center justify-end gap-3">
          <button
            onClick={onCancel}
            disabled={busy}
            className="rounded-lg px-4 py-2 text-sm font-medium text-[#c7d2e3] hover:text-white hover:bg-[#1c2638] transition-colors disabled:opacity-50"
          >
            {cancelLabel}
          </button>
          <button
            onClick={onConfirm}
            disabled={busy}
            className={`rounded-lg px-4 py-2 text-sm font-semibold transition-colors disabled:opacity-50 ${confirmClass}`}
          >
            {busy ? 'Working…' : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
