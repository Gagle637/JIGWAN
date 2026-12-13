import type { ReactNode } from 'react';
import { useEffect, useId, useRef } from 'react';

import { cn } from '@/lib/cn';

interface PopupBaseProps {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
  closeOnBackdrop?: boolean;
}

const focusableSelector
  = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

export function PopupBase({ open, onClose, title, children, footer, closeOnBackdrop = true }: PopupBaseProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const previouslyFocusedRef = useRef<Element | null>(null);
  const pointerDownOnDialogRef = useRef(false);
  const titleId = useId();

  useEffect(() => {
    const dialogEl = dialogRef.current;
    if (!dialogEl || !open) return;

    previouslyFocusedRef.current = document.activeElement;
    dialogEl.showModal();
    if (document.activeElement === dialogEl) {
      dialogEl.querySelector<HTMLElement>(focusableSelector)?.focus();
    }

    return () => {
      dialogEl.close();
      const previouslyFocused = previouslyFocusedRef.current;
      if (previouslyFocused instanceof HTMLElement && document.contains(previouslyFocused)) {
        previouslyFocused.focus();
      }
    };
  }, [open]);

  function handleCancel(event: React.SyntheticEvent<HTMLDialogElement>) {
    event.preventDefault();
    onClose();
  }

  function handlePointerDown(event: React.PointerEvent<HTMLDialogElement>) {
    pointerDownOnDialogRef.current = event.target === dialogRef.current;
  }

  function handleClick(event: React.MouseEvent<HTMLDialogElement>) {
    const closedViaBackdrop = closeOnBackdrop && event.target === dialogRef.current && pointerDownOnDialogRef.current;
    pointerDownOnDialogRef.current = false;
    if (closedViaBackdrop) onClose();
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      className="m-auto w-full max-w-sm bg-transparent p-0 backdrop:bg-foreground/40"
      onCancel={handleCancel}
      onPointerDown={handlePointerDown}
      onClick={handleClick}
    >
      <div className={cn('max-h-[85vh] overflow-y-auto border border-border bg-surface p-5')}>
        <h2 id={titleId} className="font-serif text-lg text-foreground">
          {title}
        </h2>
        <div className="mt-3 text-sm text-foreground">{children}</div>
        {footer && <div className="mt-4 flex justify-end gap-2">{footer}</div>}
      </div>
    </dialog>
  );
}
