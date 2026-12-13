import { Button } from '@/components/ui/Button';
import { cn } from '@/lib/cn';

import { PopupBase } from './PopupBase';

interface ConfirmProps {
  open: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  variant?: 'primary' | 'danger';
  pending?: boolean;
  error?: string | null;
}

function noop() {}

export function Confirm({
  open,
  onConfirm,
  onCancel,
  title,
  description,
  confirmLabel = '확인',
  cancelLabel = '취소',
  variant = 'primary',
  pending = false,
  error,
}: ConfirmProps) {
  return (
    <PopupBase
      open={open}
      onClose={pending ? noop : onCancel}
      title={title}
      closeOnBackdrop={!pending}
      footer={(
        <>
          <Button variant="ghost" disabled={pending} autoFocus={variant === 'danger'} onClick={onCancel}>
            {cancelLabel}
          </Button>
          <Button variant={variant === 'danger' ? 'danger' : 'primary'} disabled={pending} onClick={onConfirm}>
            {confirmLabel}
          </Button>
        </>
      )}
    >
      <p className={cn(variant === 'danger' && 'text-danger')}>{description}</p>
      {error && <p className="mt-2 text-sm text-danger">{error}</p>}
    </PopupBase>
  );
}
