import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';
import { AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';
import type { ToastItem } from '@/types';

interface ToastApi {
  push: (kind: ToastItem['kind'], title: string, message?: string) => void;
  success: (title: string, message?: string) => void;
  error: (title: string, message?: string) => void;
  info: (title: string, message?: string) => void;
}

const ToastContext = createContext<ToastApi | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const nextId = useRef(1);

  const dismiss = useCallback((id: number) => {
    setItems((current) => current.filter((item) => item.id !== id));
  }, []);

  const push = useCallback(
    (kind: ToastItem['kind'], title: string, message?: string) => {
      const id = nextId.current;
      nextId.current += 1;
      setItems((current) => [...current.slice(-3), { id, kind, title, message }]);
      window.setTimeout(() => dismiss(id), kind === 'error' ? 6500 : 4200);
    },
    [dismiss],
  );

  const api = useMemo<ToastApi>(
    () => ({
      push,
      success: (title, message) => push('success', title, message),
      error: (title, message) => push('error', title, message),
      info: (title, message) => push('info', title, message),
    }),
    [push],
  );

  return (
    <ToastContext.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed right-5 top-5 z-[80] flex flex-col gap-2.5">
        {items.map((item) => {
          const Icon =
            item.kind === 'success' ? CheckCircle2 : item.kind === 'error' ? AlertTriangle : Info;
          const color =
            item.kind === 'success'
              ? 'var(--green)'
              : item.kind === 'error'
                ? 'var(--red)'
                : 'var(--cyan)';
          return (
            <div className="toast" key={item.id} role="status">
              <Icon size={18} style={{ color, flex: 'none', marginTop: 1 }} />
              <div className="min-w-0 flex-1">
                <div className="text-[13px] font-semibold">{item.title}</div>
                {item.message ? (
                  <div className="mt-0.5 break-words text-[12px] leading-snug text-[var(--muted)]">
                    {item.message}
                  </div>
                ) : null}
              </div>
              <button
                type="button"
                aria-label="Dismiss notification"
                className="rounded-md p-1 text-[var(--faint)] transition-colors hover:bg-[var(--surface-2)] hover:text-[var(--text)]"
                onClick={() => dismiss(item.id)}
              >
                <X size={14} />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastApi {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside ToastProvider');
  return ctx;
}
