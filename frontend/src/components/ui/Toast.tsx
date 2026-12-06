import { useEffect } from 'react';
import { faCircleCheck, faCircleExclamation, faXmark } from '@fortawesome/free-solid-svg-icons';
import { FontAwesomeIcon } from '@fortawesome/react-fontawesome';

import { cn } from '@/lib/cn';
import type { ToastItem } from '@/lib/toastStore';
import { useToastStore } from '@/lib/toastStore';

interface ToastRowProps {
  toast: ToastItem;
}

const autoDismissMs = 6000;

function ToastRow({ toast }: ToastRowProps) {
  const dismiss = useToastStore((state) => state.dismiss);

  useEffect(() => {
    const timer = window.setTimeout(() => dismiss(toast.key), autoDismissMs);
    return () => window.clearTimeout(timer);
  }, [toast.key, dismiss]);

  return (
    <div
      role="status"
      className={cn(
        'flex items-center gap-2 rounded-md border border-l-4 border-border bg-surface px-3 py-2 text-sm shadow-sm',
        toast.tone === 'error' ? 'border-l-danger' : 'border-l-primary',
      )}
    >
      <FontAwesomeIcon
        icon={toast.tone === 'error' ? faCircleExclamation : faCircleCheck}
        className={cn('h-4 w-4', toast.tone === 'error' ? 'text-danger' : 'text-primary')}
      />
      <span className="text-foreground">{toast.message}</span>
      {toast.actionLabel && toast.onAction && (
        <button
          type="button"
          className="font-medium text-primary underline"
          onClick={() => {
            toast.onAction?.();
            dismiss(toast.key);
          }}
        >
          {toast.actionLabel}
        </button>
      )}
      <button
        type="button"
        aria-label="알림 닫기"
        className="text-foreground-muted hover:text-foreground"
        onClick={() => dismiss(toast.key)}
      >
        <FontAwesomeIcon icon={faXmark} className="h-3 w-3" />
      </button>
    </div>
  );
}

export function Toast() {
  const toasts = useToastStore((state) => state.toasts);

  if (toasts.length === 0) return null;

  return (
    <div className="absolute top-4 left-1/2 z-30 flex -translate-x-1/2 flex-col gap-2">
      {toasts.map((toast) => (
        <ToastRow key={toast.key} toast={toast} />
      ))}
    </div>
  );
}
