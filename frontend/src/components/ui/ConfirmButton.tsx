import type { KeyboardEvent, ReactNode } from 'react';
import { useCallback, useEffect, useRef, useState } from 'react';

import type { ButtonSize, ButtonVariant } from '@/components/ui/Button';
import { Button } from '@/components/ui/Button';

interface ConfirmButtonProps {
  children: ReactNode;
  confirmLabel: string;
  confirmAnnouncement?: string;
  ariaLabel?: string;
  onConfirm: () => void;
  onArmedChange?: (armed: boolean) => void;
  variant?: ButtonVariant;
  size?: ButtonSize;
  className?: string;
  disabled?: boolean;
}

const armedDurationMs = 4000;

export function ConfirmButton({
  children,
  confirmLabel,
  confirmAnnouncement = '한 번 더 누르면 삭제돼요',
  ariaLabel,
  onConfirm,
  onArmedChange,
  variant = 'ghost',
  size = 'md',
  className,
  disabled,
}: ConfirmButtonProps) {
  const [armed, setArmed] = useState(false);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const timeoutRef = useRef<number | undefined>(undefined);

  const disarm = useCallback(() => {
    window.clearTimeout(timeoutRef.current);
    setArmed(false);
    onArmedChange?.(false);
  }, [onArmedChange]);

  useEffect(() => {
    if (!armed) return;

    function handlePointerDown(event: PointerEvent) {
      if (buttonRef.current && event.target instanceof Node && !buttonRef.current.contains(event.target)) {
        disarm();
      }
    }

    document.addEventListener('pointerdown', handlePointerDown);
    return () => document.removeEventListener('pointerdown', handlePointerDown);
  }, [armed, disarm]);

  useEffect(() => () => window.clearTimeout(timeoutRef.current), []);

  function handleClick() {
    if (!armed) {
      setArmed(true);
      onArmedChange?.(true);
      timeoutRef.current = window.setTimeout(disarm, armedDurationMs);
      return;
    }
    disarm();
    onConfirm();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLButtonElement>) {
    if (event.key === 'Escape' && armed) disarm();
  }

  return (
    <span className="relative inline-flex">
      <Button
        ref={buttonRef}
        variant={armed ? 'danger' : variant}
        size={size}
        className={className}
        disabled={disabled}
        aria-label={ariaLabel ? (armed ? confirmLabel : ariaLabel) : undefined}
        onClick={handleClick}
        onKeyDown={handleKeyDown}
      >
        {armed ? confirmLabel : children}
      </Button>
      <span className="sr-only" aria-live="polite">
        {armed ? confirmAnnouncement : ''}
      </span>
    </span>
  );
}
