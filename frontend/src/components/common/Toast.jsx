import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-react';

const ToastContext = createContext(null);

let idCounter = 0;

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const remove = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const push = useCallback((toast) => {
    const id = ++idCounter;
    const item = {
      id,
      type: toast.type || 'info',
      title: toast.title || '',
      message: toast.message || '',
      duration: toast.duration ?? 3800,
    };
    setToasts((prev) => [...prev.slice(-3), item]);
    if (item.duration > 0) {
      setTimeout(() => remove(id), item.duration);
    }
    return id;
  }, [remove]);

  const api = useMemo(() => ({
    push,
    success: (message, title = 'Success') => push({ type: 'success', title, message }),
    error: (message, title = 'Something went wrong') => push({ type: 'error', title, message, duration: 5000 }),
    info: (message, title = 'Notice') => push({ type: 'info', title, message }),
  }), [push]);

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="fixed bottom-5 right-5 z-[100] flex flex-col gap-3 w-[min(360px,calc(100vw-2.5rem))] pointer-events-none">
        {toasts.map((t) => (
          <ToastItem key={t.id} toast={t} onClose={() => remove(t.id)} />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

function ToastItem({ toast, onClose }) {
  const styles = {
    success: {
      icon: CheckCircle2,
      iconClass: 'text-emerald-400',
      bar: 'bg-emerald-400',
    },
    error: {
      icon: AlertCircle,
      iconClass: 'text-rose-400',
      bar: 'bg-rose-400',
    },
    info: {
      icon: Info,
      iconClass: 'text-[#8da2ff]',
      bar: 'bg-[#6d8cff]',
    },
  };
  const s = styles[toast.type] || styles.info;
  const Icon = s.icon;
  return (
    <div className="pointer-events-auto animate-fade-slide-in rounded-xl border border-[#24324a] bg-[#141b2a]/95 backdrop-blur-md shadow-2xl overflow-hidden">
      <div className="flex items-start gap-3 p-4">
        <Icon className={`h-5 w-5 mt-0.5 shrink-0 ${s.iconClass}`} />
        <div className="flex-1 min-w-0">
          {toast.title && <div className="text-sm font-semibold text-[#eef2f8]">{toast.title}</div>}
          {toast.message && <div className="text-xs text-[#9aa7bc] mt-0.5 leading-relaxed">{toast.message}</div>}
        </div>
        <button
          onClick={onClose}
          className="text-[#6b7a91] hover:text-[#eef2f8] transition-colors p-0.5 -mr-1 -mt-0.5"
          aria-label="Dismiss notification"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
      <div className={`h-0.5 ${s.bar} opacity-60`} />
    </div>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within ToastProvider');
  return ctx;
}
